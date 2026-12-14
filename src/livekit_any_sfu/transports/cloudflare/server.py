"""Serve a LiveKit ``AgentServer`` on Cloudflare Realtime SFU.

```python
from livekit.agents import AgentServer, JobContext, ...
from livekit_any_sfu.transports import cloudflare

server = AgentServer()

@server.rtc_session()
async def my_agent(ctx: JobContext):
    ...
    await session.start(agent=Assistant(), room=ctx.room)

if __name__ == "__main__":
    cloudflare.run_app(server)  # in place of cli.run_app(server)
```

Each browser call runs the entrypoint once (see ``livekit_any_sfu.runner``). The app here
serves a test page at ``/``, the HTTP API a browser uses to publish its mic and hear the
agent, and the WebSocket endpoints Cloudflare's adapters dial.

HTTP API (JSON):

- ``POST /api/publish {sdp, mid}`` -> ``{sessionId, answer}``: publish the browser's mic
  (one sendonly audio transceiver) as track ``mic``.
- ``POST /api/call {sessionId}`` -> ``{callId, offer}``: create the agent's track; answer it.
- ``POST /api/answer {callId, sdp}``: send that answer; the entrypoint runs now.
- ``GET /api/stats?callId=`` -> live call stats.
- ``POST /api/hangup {callId}``: end the call.
"""

from __future__ import annotations

import json
import logging
import os
import sys
from importlib import resources

import aiohttp
from aiohttp import web
from livekit.agents import AgentServer

from ...runner import CallRunner
from ...serve import serve
from .api import CloudflareError, RealtimeSFU
from .transport import CloudflareAdapters, CloudflareTransport

logger = logging.getLogger("livekit_any_sfu.cloudflare")

MIC_TRACK = "mic"


def run_app(
    server: AgentServer,
    *,
    app_id: str | None = None,
    app_secret: str | None = None,
    public_url: str | None = None,
    host: str = "0.0.0.0",
    port: int | None = None,
    tunnel: bool = True,
    playground: bool = True,
) -> None:
    """Serve ``server``'s entrypoint on Cloudflare Realtime SFU (blocking).

    Arguments fall back to the environment: ``app_id`` CF_APP_ID, ``app_secret``
    CF_APP_SECRET, ``public_url`` PUBLIC_URL, ``port`` PORT (8080). Cloudflare dials this
    server, so it needs a public https URL; without one, a cloudflared quick tunnel is used
    if cloudflared is installed.
    """
    app_id = app_id or os.environ.get("CF_APP_ID", "")
    app_secret = app_secret or os.environ.get("CF_APP_SECRET", "")
    port = port or int(os.environ.get("PORT", "8080"))
    if len(sys.argv) <= 1 or sys.argv[1] not in ("-h", "--help", "help"):
        missing = [n for n, v in (("CF_APP_ID", app_id), ("CF_APP_SECRET", app_secret)) if not v]
        if missing:
            raise SystemExit(f"missing {', '.join(missing)} (Cloudflare Realtime SFU app)")

    async def make_app(url: str) -> web.Application:
        return create_app(
            server, app_id=app_id, app_secret=app_secret, public_url=url, playground=playground
        )

    serve(
        make_app,
        public_url=public_url or os.environ.get("PUBLIC_URL", ""),
        host=host,
        port=port,
        tunnel=tunnel,
        help_text=_HELP,
    )


_STATE = web.AppKey("cloudflare_state", object)


class _State:
    def __init__(self, server: AgentServer, sfu: RealtimeSFU | None, public_url: str) -> None:
        self.runner = CallRunner(server)
        self.sfu = sfu
        self.public_url = public_url
        self.adapters: CloudflareAdapters | None = None
        self.http: aiohttp.ClientSession | None = None
        self.calls: dict[str, tuple[str, CloudflareTransport]] = {}  # id -> (browser, t)
        self.started: set[str] = set()


def create_app(
    server: AgentServer,
    *,
    app_id: str = "",
    app_secret: str = "",
    public_url: str,
    playground: bool = True,
    sfu: RealtimeSFU | None = None,
) -> web.Application:
    """The aiohttp app ``run_app`` serves. Use it to mount the agent in your own app, or to
    test with a stand-in ``sfu``."""
    st = _State(server, sfu, public_url.rstrip("/"))
    app = web.Application(middlewares=[_errors])
    app[_STATE] = st

    async def startup(_: web.Application) -> None:
        if st.sfu is None:
            st.http = aiohttp.ClientSession()
            st.sfu = RealtimeSFU(app_id, app_secret, st.http)
        st.adapters = CloudflareAdapters(st.sfu, st.public_url)
        await st.runner.start()

    async def shutdown(_: web.Application) -> None:
        await st.runner.aclose()
        if st.adapters is not None:
            await st.adapters.close_all()
        if st.http is not None:
            await st.http.close()

    app.on_startup.append(startup)
    app.on_cleanup.append(shutdown)
    if playground:
        app.router.add_get("/", _index)
    app.router.add_post("/api/publish", _publish)
    app.router.add_post("/api/call", _call)
    app.router.add_post("/api/answer", _answer)
    app.router.add_post("/api/hangup", _hangup)
    app.router.add_get("/api/stats", _stats)
    app.router.add_get("/cf-adapter/{call_id}/{direction}", _adapter_ws)
    return app


def _state(request: web.Request) -> _State:
    return request.app[_STATE]  # type: ignore[return-value]


async def _index(_: web.Request) -> web.Response:
    page = resources.files(__package__).joinpath("static/index.html").read_text()
    return web.Response(text=page, content_type="text/html")


async def _publish(request: web.Request) -> web.Response:
    st = _state(request)
    body = await request.json()
    session_id = await st.sfu.new_session()
    answer = await st.sfu.publish_tracks(
        session_id, body["sdp"], [{"location": "local", "mid": body["mid"], "trackName": MIC_TRACK}]
    )
    return web.json_response({"sessionId": session_id, "answer": answer})


async def _call(request: web.Request) -> web.Response:
    st = _state(request)
    browser_session = (await request.json())["sessionId"]
    t = await st.adapters.connect(browser_session, MIC_TRACK)
    try:
        pulled = await st.sfu.pull_tracks(browser_session, [t.agent_track])
    except CloudflareError:
        await t.aclose()
        raise
    st.calls[t.id] = (browser_session, t)
    return web.json_response({"callId": t.id, "offer": pulled["sessionDescription"]})


async def _answer(request: web.Request) -> web.Response:
    st = _state(request)
    body = await request.json()
    call_id = body.get("callId", "")
    entry = st.calls.get(call_id)
    if entry is None:
        raise web.HTTPNotFound()
    browser_session, t = entry
    await st.sfu.renegotiate(browser_session, body["sdp"])
    if call_id not in st.started:
        st.started.add(call_id)
        task = st.runner.spawn_call(call_id, t)
        task.add_done_callback(lambda _: _ended(st, call_id))
    return web.json_response({"ok": True})


def _ended(st: _State, call_id: str) -> None:
    entry = st.calls.pop(call_id, None)
    st.started.discard(call_id)
    if entry is not None:
        logger.info("call %s: ended, stats %s", call_id, json.dumps(entry[1].stats.as_dict()))


async def _hangup(request: web.Request) -> web.Response:
    st = _state(request)
    call_id = (await request.json()).get("callId", "")
    entry = st.calls.get(call_id)
    if entry is not None:
        await entry[1].aclose()
        if call_id not in st.started:
            st.calls.pop(call_id, None)
    return web.json_response({"ok": True})


async def _stats(request: web.Request) -> web.Response:
    entry = _state(request).calls.get(request.query.get("callId", ""))
    if entry is None:
        raise web.HTTPNotFound()
    return web.json_response(entry[1].stats.as_dict())


async def _adapter_ws(request: web.Request) -> web.StreamResponse:
    return await _state(request).adapters.handle(request)


@web.middleware
async def _errors(request: web.Request, handler):  # type: ignore[no-untyped-def]
    try:
        return await handler(request)
    except CloudflareError as e:
        logger.error("%s", e)
        return web.json_response({"error": str(e)}, status=502)


_HELP = """usage: python {prog}

Serves your LiveKit Agents entrypoint on Cloudflare Realtime SFU.
Open the printed URL in a browser and press Start call.

environment:
  CF_APP_ID, CF_APP_SECRET   Cloudflare Realtime SFU app (dashboard > Realtime > Serverless SFU)
  PUBLIC_URL                 https URL that reaches this server; if unset and cloudflared is
                             installed, a quick tunnel is started for you
  PORT                       port to listen on (default 8080)
"""
