"""Write the API reference as JSON, read from the package's source with ``ast``.

Nothing is imported, so it runs with any Python 3.9+ and no dependencies. Each page is one
public module; its names come from the package's ``__all__`` (or, without one, every public
top-level name), and each name's signature and docstring come from where it is defined.
"""

from __future__ import annotations

import ast
import inspect
import json
import re
import sys
from pathlib import Path

PKG = Path(__file__).resolve().parents[2] / "src" / "livekit_any_sfu"

PAGES = [
    ("core", "livekit_any_sfu", PKG / "__init__.py"),
    ("runner", "livekit_any_sfu.runner", PKG / "runner.py"),
    (
        "cloudflare",
        "livekit_any_sfu.transports.cloudflare",
        PKG / "transports/cloudflare/__init__.py",
    ),
    ("daily", "livekit_any_sfu.transports.daily", PKG / "transports/daily/__init__.py"),
]


def md(doc: str | None) -> str:
    """reST-ish docstring to Markdown: ``x`` to `x`, ``Usage::`` blocks to code fences."""
    if not doc:
        return ""
    text = inspect.cleandoc(doc)
    text = re.sub(r"``([^`]+)``", r"`\1`", text)
    out: list[str] = []
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.rstrip().endswith("::") and not line.strip().startswith("```"):
            out.append(line.rstrip()[:-1] + (":" if not line.rstrip().endswith(" ::") else ""))
            i += 1
            block: list[str] = []
            while i < len(lines) and (not lines[i].strip() or lines[i].startswith("    ")):
                block.append(lines[i][4:] if lines[i].startswith("    ") else "")
                i += 1
            while block and not block[-1]:
                block.pop()
            while block and not block[0]:
                block.pop(0)
            out += ["", "```python", *block, "```", ""]
            continue
        if (
            line.startswith("    ")
            and (not out or not out[-1].startswith("    "))
            and out
            and out[-1] == ""
        ):
            # an indented block after a blank line: a diagram or example, keep it as code
            block = []
            while i < len(lines) and (not lines[i].strip() or lines[i].startswith("    ")):
                block.append(lines[i][4:] if lines[i].startswith("    ") else "")
                i += 1
            while block and not block[-1]:
                block.pop()
            out += ["```", *block, "```", ""]
            continue
        out.append(line)
        i += 1
    return "\n".join(out).strip()


def split_top(s: str) -> list[str]:
    """Split a parameter list at its top-level commas."""
    out, depth, cur = [], 0, ""
    for ch in s:
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return [
        re.sub(r"(?<=[\w\])'\"])=(?=\S)", " = ", p) if ":" in p.split("=")[0] else p for p in out
    ]


def args_of(fn: ast.FunctionDef | ast.AsyncFunctionDef, drop_self: bool) -> str:
    a = fn.args
    if drop_self and a.args and a.args[0].arg in ("self", "cls"):
        a = ast.arguments(
            posonlyargs=a.posonlyargs,
            args=a.args[1:],
            vararg=a.vararg,
            kwonlyargs=a.kwonlyargs,
            kw_defaults=a.kw_defaults,
            kwarg=a.kwarg,
            defaults=a.defaults[-len(a.args[1:]) :] if a.args[1:] and a.defaults else [],
        )
    params = split_top(ast.unparse(a))
    one = ", ".join(params)
    sig = f"({one})" if len(one) <= 72 else "(\n" + "".join(f"    {x},\n" for x in params) + ")"
    if fn.returns is not None:
        sig += f" -> {ast.unparse(fn.returns)}"
    return sig


def describe_fn(fn: ast.FunctionDef | ast.AsyncFunctionDef, drop_self: bool = False) -> dict:
    prefix = "async def " if isinstance(fn, ast.AsyncFunctionDef) else "def "
    return {
        "kind": "function",
        "name": fn.name,
        "signature": f"{prefix}{fn.name}{args_of(fn, drop_self)}",
        "doc": md(ast.get_docstring(fn)),
    }


def describe_class(cls: ast.ClassDef) -> dict:
    bases = ", ".join(ast.unparse(b) for b in cls.bases)
    is_dataclass = any(
        (isinstance(d, ast.Name) and d.id == "dataclass")
        or (isinstance(d, ast.Call) and getattr(d.func, "id", "") == "dataclass")
        for d in cls.decorator_list
    )
    fields, members, init = [], [], None
    for node in cls.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            if node.target.id.startswith("_"):
                continue
            f = f"{node.target.id}: {ast.unparse(node.annotation)}"
            if node.value is not None:
                f += f" = {ast.unparse(node.value)}"
            fields.append(f)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if node.name == "__init__":
                init = node
            elif not node.name.startswith("_"):
                deco = {ast.unparse(d) for d in node.decorator_list}
                if "property" in deco:
                    ret = f": {ast.unparse(node.returns)}" if node.returns is not None else ""
                    members.append(
                        {
                            "kind": "property",
                            "name": node.name,
                            "signature": f"{node.name}{ret}",
                            "doc": md(ast.get_docstring(node)),
                        }
                    )
                else:
                    m = describe_fn(node, drop_self=True)
                    if "classmethod" in deco:
                        m["signature"] = "@classmethod " + m["signature"]
                    members.append(m)
    sig = f"class {cls.name}"
    if init is not None:
        sig += args_of(init, drop_self=True).replace(" -> None", "")
    elif bases:
        sig += f"({bases})"
    return {
        "kind": "class",
        "name": cls.name,
        "signature": sig,
        "dataclass": is_dataclass,
        "fields": fields if (is_dataclass or "Protocol" in bases) else [],
        "doc": md(ast.get_docstring(cls)),
        "members": members,
    }


def defs_in(path: Path) -> dict[str, dict]:
    tree = ast.parse(path.read_text())
    found: dict[str, dict] = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            found[node.name] = describe_class(node)
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found[node.name] = describe_fn(node)
        elif (
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Name)
        ):
            name = node.targets[0].id
            if name.isupper():
                found[name] = {
                    "kind": "constant",
                    "name": name,
                    "signature": f"{name} = {ast.unparse(node.value)}",
                    "doc": "",
                }
    return found


def page(slug: str, module: str, path: Path) -> dict:
    tree = ast.parse(path.read_text())
    doc = md(ast.get_docstring(tree))
    exported = None
    sources: dict[str, Path] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            getattr(t, "id", "") == "__all__" for t in node.targets
        ):
            exported = [ast.literal_eval(e) for e in node.value.elts]
        if isinstance(node, ast.ImportFrom) and node.level == 1 and node.module:
            for alias in node.names:
                sources[alias.asname or alias.name] = path.parent / (
                    node.module.replace(".", "/") + ".py"
                )
    local = defs_in(path)
    if exported is None:
        # no __all__: the public classes (the module's helpers for its own transports stay out)
        exported = [n for n, it in local.items() if not n.startswith("_") and it["kind"] == "class"]
    items = []
    for name in exported:
        src = sources.get(name)
        item = (defs_in(src) if src else local).get(name)
        if item is not None:
            items.append(item)
    order = {"function": 0, "class": 1, "constant": 2}
    items.sort(key=lambda it: order[it["kind"]])
    return {"slug": slug, "module": module, "doc": doc, "items": items}


if __name__ == "__main__":
    json.dump([page(*p) for p in PAGES], sys.stdout, indent=1)
