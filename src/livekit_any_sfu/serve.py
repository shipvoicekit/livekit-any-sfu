"""Host a transport's aiohttp app: logging, ``--help``, a public URL, then serve.

Each transport's ``run_app(server)`` builds its app and hands it to ``serve``. Everything
here is SFU-agnostic.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import os
import re
import shutil
import sys
from collections.abc import Awaitable, Callable
from pathlib import Path

from aiohttp import web

logger = logging.getLogger("livekit_any_sfu")

_TUNNEL_URL = re.compile(rb"https://[a-z0-9-]+\.trycloudflare\.com")


def serve(
    make_app: Callable[[str], Awaitable[web.Application]],
    *,
    public_url: str = "",
    host: str = "0.0.0.0",
    port: int = 8080,
    tunnel: bool = True,
    help_text: str = "",
) -> None:
    """Serve ``await make_app(public_url)`` until interrupted (blocking).

    Without ``public_url``, a ``cloudflared`` quick tunnel to ``port`` provides one when
    ``tunnel`` is on and ``cloudflared`` is installed.
    """
    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
        )
    if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help", "help"):
        print(help_text.format(prog=os.path.basename(sys.argv[0])))
        return

    async def build() -> web.Application:
        url = public_url.rstrip("/")
        stop_tunnel: Callable[[], None] | None = None
        if not url:
            if not (tunnel and shutil.which("cloudflared")):
                raise SystemExit(
                    "PUBLIC_URL is not set. The SFU must reach this server over https: set "
                    "PUBLIC_URL, or install cloudflared and a quick tunnel starts for you."
                )
            url, stop_tunnel = await quick_tunnel(port)
        app = await make_app(url)
        if stop_tunnel is not None:

            async def _stop(_: web.Application) -> None:
                stop_tunnel()

            app.on_cleanup.append(_stop)
        logger.info("ready: open %s", url)
        return app

    web.run_app(
        build(),
        host=host,
        port=port,
        access_log=None,  # SFU callback URLs can carry secrets in the query string
        print=None,
    )


async def quick_tunnel(port: int) -> tuple[str, Callable[[], None]]:
    """Start ``cloudflared tunnel --url http://localhost:{port}``; return its URL and a stop."""
    logger.info("PUBLIC_URL not set; starting a cloudflared quick tunnel")
    proc = await asyncio.create_subprocess_exec(
        "cloudflared",
        "tunnel",
        "--no-autoupdate",
        "--url",
        f"http://localhost:{port}",
        stdout=asyncio.subprocess.DEVNULL,
        stderr=asyncio.subprocess.PIPE,
    )
    assert proc.stderr is not None
    stderr = proc.stderr

    async def find_url() -> str | None:
        while line := await stderr.readline():
            if m := _TUNNEL_URL.search(line):
                return m.group(0).decode()
        return None

    def stop() -> None:
        if proc.returncode is None:
            proc.terminate()

    url = None
    with contextlib.suppress(asyncio.TimeoutError):
        url = await asyncio.wait_for(find_url(), 30)
    if not url:
        stop()
        raise SystemExit("cloudflared did not print a tunnel URL; set PUBLIC_URL instead")
    drain = asyncio.create_task(_drain(stderr))  # keep cloudflared's pipe from filling
    proc._drain_task = drain  # type: ignore[attr-defined]  # keep a reference
    return url, stop


async def _drain(stream: asyncio.StreamReader) -> None:
    with contextlib.suppress(Exception):
        while await stream.readline():
            pass


def update_env_file(path: Path, values: dict[str, str]) -> None:
    """Set ``KEY=value`` lines in a .env file, keeping every other line. Created mode 600."""
    lines = path.read_text().splitlines() if path.exists() else []
    left = dict(values)
    out = []
    for line in lines:
        key = line.split("=", 1)[0].strip().removeprefix("export ").strip()
        if "=" in line and not line.lstrip().startswith("#") and key in left:
            out.append(f"{key}={left.pop(key)}")
        else:
            out.append(line)
    out += [f"{k}={v}" for k, v in left.items()]
    if not path.exists():
        path.touch(mode=0o600)
    path.write_text("\n".join(out) + "\n")
