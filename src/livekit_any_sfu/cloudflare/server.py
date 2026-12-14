"""A ready-made agent server for Cloudflare Realtime SFU, shaped like LiveKit's ``AgentServer``.

```python
server = cloudflare.AgentServer()

@server.rtc_session()
async def entrypoint(ctx: cloudflare.JobContext):
    session = AgentSession(stt=..., llm=..., tts=..., vad=...)
    await ctx.start(session, agent=Assistant())
    await session.generate_reply(instructions="Greet the user.")

if __name__ == "__main__":
    server.run()
```

The server owns all the plumbing: an aiohttp app with a test page at ``/``, the HTTP API a
browser uses to publish its mic and get the agent's track, the WebSocket endpoints
Cloudflare's adapters dial, per-call stats, and teardown. One call = one entrypoint run.

HTTP API (JSON, used by the bundled page; use it from your own frontend too):

- ``POST /api/publish {sdp, mid}`` -> ``{sessionId, answer}``: publish the browser's mic
  (one audio transceiver, sendonly) as track ``mic``.
- ``POST /api/call {sessionId}`` -> ``{callId, offer}``: create the agent; answer ``offer``.
- ``POST /api/answer {callId, sdp}``: send that answer; the entrypoint runs now.
- ``GET /api/stats?callId=`` -> live call stats.
- ``POST /api/hangup {callId}``: end the call.
"""

from __future__ import annotations

import asyncio
import contextlib
import inspect
import json
import logging
import os
import re
import shutil
import sys
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from importlib import resources
from typing import Any

import aiohttp
from aiohttp import web
from livekit.agents import Agent, AgentSession

from ..session import start_session, wait_for_end
from ..stats import CallStats
from .api import CloudflareError, RealtimeSFU
from .transport import CloudflareAdapters, CloudflareTransport

logger = logging.getLogger("livekit_any_sfu.cloudflare")

MIC_TRACK = "mic"


@dataclass
class JobProcess:
    """Shared across calls in this process; ``setup_fnc`` fills ``userdata`` once."""

    userdata: dict[str, Any] = field(default_factory=dict)


class JobContext:
    """What an entrypoint gets for one call, like LiveKit's ``JobContext``."""

    def __init__(self, transport: CloudflareTransport, proc: JobProcess) -> None:
        self.transport = transport
        self.proc = proc
        self.session: AgentSession | None = None
        self._shutdown: list[Callable[[], Any]] = []

    @property
    def call_id(self) -> str:
        return self.transport.id

    @property
    def stats(self) -> CallStats:
        return self.transport.stats

    async def start(self, session: AgentSession, agent: Agent, **start_kwargs: Any) -> None:
        """Wire ``session`` to the caller's audio and start it (in place of
        ``session.start(agent, room=ctx.room)``). Extra kwargs go to ``session.start``."""
        self.session = session
        await start_session(session, agent, self.transport, **start_kwargs)

    def add_shutdown_callback(self, callback: Callable[[], Any]) -> None:
        """Run ``callback`` (sync or async) when the call ends."""
        self._shutdown.append(callback)

    async def shutdown(self) -> None:
        """End the call."""
        self.transport.closed.set()


Entrypoint = Callable[[JobContext], Awaitable[None]]


@dataclass
class _Call:
    browser_session: str
    transport: CloudflareTransport
    task: asyncio.Task[None] | None = None


class AgentServer:
    """Runs an entrypoint per browser call on Cloudflare Realtime SFU.

    Every argument falls back to an environment variable:
    ``app_id`` CF_APP_ID, ``app_secret`` CF_APP_SECRET, ``public_url`` PUBLIC_URL,
    ``port`` PORT (8080). ``public_url`` must be an https URL that reaches this server,
    because Cloudflare dials it. Without one, ``run()`` starts a ``cloudflared`` quick
    tunnel if ``cloudflared`` is installed (``tunnel=False`` turns that off).
    """

    def __init__(
        self,
        *,
        app_id: str | None = None,
        app_secret: str | None = None,
        public_url: str | None = None,
        host: str = "0.0.0.0",
        port: int | None = None,
        playground: bool = True,
        tunnel: bool = True,
        setup_fnc: Callable[[JobProcess], Any] | None = None,
    ) -> None:
        self.app_id = app_id or os.environ.get("CF_APP_ID", "")
        self.app_secret = app_secret or os.environ.get("CF_APP_SECRET", "")
        self.public_url = (public_url or os.environ.get("PUBLIC_URL", "")).rstrip("/")
        self.host = host
        self.port = port or int(os.environ.get("PORT", "8080"))
        self.playground = playground
        self.tunnel = tunnel
        self.setup_fnc = setup_fnc
        self.proc = JobProcess()
        self._entrypoint: Entrypoint | None = None
        self._calls: dict[str, _Call] = {}
        self._sfu: RealtimeSFU | None = None
        self._adapters: CloudflareAdapters | None = None
        self._http: aiohttp.ClientSession | None = None
        self._tunnel_proc: asyncio.subprocess.Process | None = None
        self._drain_task: asyncio.Task[None] | None = None

    # -- registration ----------------------------------------------------------------

    def rtc_session(
        self, func: Entrypoint | None = None, *, agent_name: str = ""
    ) -> Entrypoint | Callable[[Entrypoint], Entrypoint]:
        """Decorator for the per-call entrypoint, like ``AgentServer.rtc_session``.

        ``agent_name`` is accepted for compatibility; every call runs this entrypoint.
        """

        def register(f: Entrypoint) -> Entrypoint:
            self._entrypoint = f
            return f

        return register(func) if func is not None else register

    # -- app -------------------------------------------------------------------------

    def make_app(self, sfu: RealtimeSFU | None = None) -> web.Application:
        """The aiohttp app. ``run()`` uses it; you can also mount or test it directly."""
        app = web.Application(middlewares=[_errors])
        app.on_startup.append(self._startup)
        app.on_shutdown.append(self._on_shutdown)
        app.on_cleanup.append(self._cleanup)
        self._sfu = sfu
        if self.playground:
            app.router.add_get("/", self._index)
        app.router.add_post("/api/publish", self._publish)
        app.router.add_post("/api/call", self._call)
        app.router.add_post("/api/answer", self._answer)
        app.router.add_post("/api/hangup", self._hangup)
        app.router.add_get("/api/stats", self._stats)
        app.router.add_get("/cf-adapter/{call_id}/{direction}", self._adapter_ws)
        return app

    def run(self) -> None:
        """Start serving (blocking), like ``cli.run_app(server)``."""
        _setup_logging()
        if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help", "help"):
            print(_HELP.format(prog=os.path.basename(sys.argv[0])))
            return
        web.run_app(
            self._serve(),
            host=self.host,
            port=self.port,
            access_log=None,  # adapter URLs carry a token in the query string
            print=None,
        )

    async def _serve(self) -> web.Application:
        if not self.public_url:
            if self.tunnel and shutil.which("cloudflared"):
                self.public_url = await self._start_tunnel()
            else:
                raise SystemExit(
                    "PUBLIC_URL is not set. Cloudflare must reach this server over https: set "
                    "PUBLIC_URL, or install cloudflared and a quick tunnel starts for you."
                )
        app = self.make_app()
        logger.info("agent server ready: open %s", self.public_url)
        return app

    # -- lifecycle -------------------------------------------------------------------

    async def _startup(self, app: web.Application) -> None:
        if self._entrypoint is None:
            raise RuntimeError("no entrypoint: decorate one with @server.rtc_session()")
        if self._sfu is None:
            creds = (("CF_APP_ID", self.app_id), ("CF_APP_SECRET", self.app_secret))
            missing = [name for name, value in creds if not value]
            if missing:
                raise SystemExit(f"missing {', '.join(missing)} (Cloudflare Realtime SFU app)")
            self._http = aiohttp.ClientSession()
            self._sfu = RealtimeSFU(self.app_id, self.app_secret, self._http)
        self._adapters = CloudflareAdapters(self._sfu, self.public_url or "https://localhost")
        if self.setup_fnc is not None:
            result = self.setup_fnc(self.proc)
            if inspect.isawaitable(result):
                await result

    async def _on_shutdown(self, app: web.Application) -> None:
        for call in list(self._calls.values()):
            await call.transport.aclose()
        tasks = [c.task for c in self._calls.values() if c.task]
        if tasks:
            await asyncio.wait(tasks, timeout=5)

    async def _cleanup(self, app: web.Application) -> None:
        if self._http is not None:
            await self._http.close()
        if self._tunnel_proc is not None and self._tunnel_proc.returncode is None:
            self._tunnel_proc.terminate()

    async def _start_tunnel(self) -> str:
        logger.info("PUBLIC_URL not set; starting a cloudflared quick tunnel")
        proc = await asyncio.create_subprocess_exec(
            "cloudflared",
            "tunnel",
            "--no-autoupdate",
            "--url",
            f"http://localhost:{self.port}",
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.PIPE,
        )
        self._tunnel_proc = proc
        assert proc.stderr is not None
        stderr = proc.stderr
        pattern = re.compile(rb"https://[a-z0-9-]+\.trycloudflare\.com")

        async def find_url() -> str | None:
            while line := await stderr.readline():
                if m := pattern.search(line):
                    return m.group(0).decode()
            return None

        with contextlib.suppress(asyncio.TimeoutError):
            url = await asyncio.wait_for(find_url(), 30)
            if url:
                self._drain_task = asyncio.create_task(_drain(stderr))
                return url
        proc.terminate()
        raise SystemExit("cloudflared did not print a tunnel URL; set PUBLIC_URL instead")

    # -- HTTP API --------------------------------------------------------------------

    async def _index(self, _: web.Request) -> web.Response:
        page = resources.files(__package__).joinpath("static/index.html").read_text()
        return web.Response(text=page, content_type="text/html")

    async def _publish(self, request: web.Request) -> web.Response:
        assert self._sfu is not None
        body = await request.json()
        session_id = await self._sfu.new_session()
        answer = await self._sfu.publish_tracks(
            session_id,
            body["sdp"],
            [{"location": "local", "mid": body["mid"], "trackName": MIC_TRACK}],
        )
        return web.json_response({"sessionId": session_id, "answer": answer})

    async def _call(self, request: web.Request) -> web.Response:
        assert self._sfu is not None and self._adapters is not None
        browser_session = (await request.json())["sessionId"]
        t = await self._adapters.connect(browser_session, MIC_TRACK)
        try:
            pulled = await self._sfu.pull_tracks(browser_session, [t.agent_track])
        except CloudflareError:
            await t.aclose()
            raise
        self._calls[t.id] = _Call(browser_session, t)
        return web.json_response({"callId": t.id, "offer": pulled["sessionDescription"]})

    async def _answer(self, request: web.Request) -> web.Response:
        assert self._sfu is not None
        body = await request.json()
        call = self._calls.get(body.get("callId", ""))
        if call is None:
            raise web.HTTPNotFound()
        await self._sfu.renegotiate(call.browser_session, body["sdp"])
        if call.task is None:
            call.task = asyncio.create_task(self._run_call(call))
        return web.json_response({"ok": True})

    async def _hangup(self, request: web.Request) -> web.Response:
        call = self._calls.get((await request.json()).get("callId", ""))
        if call:
            await call.transport.aclose()
            if call.task is None:
                self._calls.pop(call.transport.id, None)
        return web.json_response({"ok": True})

    async def _stats(self, request: web.Request) -> web.Response:
        call = self._calls.get(request.query.get("callId", ""))
        if call is None:
            raise web.HTTPNotFound()
        return web.json_response(call.transport.stats.as_dict())

    async def _adapter_ws(self, request: web.Request) -> web.StreamResponse:
        assert self._adapters is not None
        return await self._adapters.handle(request)

    # -- per call --------------------------------------------------------------------

    async def _run_call(self, call: _Call) -> None:
        assert self._entrypoint is not None
        t = call.transport
        ctx = JobContext(t, self.proc)
        try:
            await self._entrypoint(ctx)
            if ctx.session is None:
                logger.warning("call %s: entrypoint returned without ctx.start(...)", t.id)
            await wait_for_end(ctx.session, t)
        except Exception:
            logger.exception("call %s: entrypoint failed", t.id)
            if ctx.session is not None:
                with contextlib.suppress(Exception):
                    await ctx.session.aclose()
            await t.aclose()
        finally:
            for cb in ctx._shutdown:
                with contextlib.suppress(Exception):
                    r = cb()
                    if inspect.isawaitable(r):
                        await r
            self._calls.pop(t.id, None)
            logger.info("call %s: ended, stats %s", t.id, json.dumps(t.stats.as_dict()))


def run_app(server: AgentServer) -> None:
    """Same as ``server.run()``; mirrors ``livekit.agents.cli.run_app``."""
    server.run()


@web.middleware
async def _errors(request: web.Request, handler):  # type: ignore[no-untyped-def]
    try:
        return await handler(request)
    except CloudflareError as e:
        logger.error("%s", e)
        return web.json_response({"error": str(e)}, status=502)


async def _drain(stream: asyncio.StreamReader) -> None:
    with contextlib.suppress(Exception):
        while await stream.readline():
            pass


def _setup_logging() -> None:
    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
        )


_HELP = """usage: python {prog}

Serves a LiveKit Agents entrypoint on Cloudflare Realtime SFU.
Open the printed URL in a browser and press Start call.

environment:
  CF_APP_ID, CF_APP_SECRET   Cloudflare Realtime SFU app (dashboard > Realtime > Serverless SFU)
  PUBLIC_URL                 https URL that reaches this server; if unset and cloudflared is
                             installed, a quick tunnel is started for you
  PORT                       port to listen on (default 8080)
"""
