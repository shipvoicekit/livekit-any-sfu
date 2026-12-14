"""Browser <-> Cloudflare Realtime SFU <-> LiveKit Agents, in one process.

Call flow
1. The page publishes its mic to the SFU (``/api/publish``) as track ``mic``.
2. ``/api/call`` asks livekit-any-sfu for a transport: two WebSocket adapters, one hearing
   ``mic``, one publishing the agent's voice. Then the SFU is asked to send the agent track
   to the browser's session.
3. The page answers that offer (``/api/answer``) and the AgentSession starts.

Run from the repo root:  uv run python examples/cloudflare_web/server.py
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from pathlib import Path

import aiohttp
from aiohttp import web

sys.path.insert(0, str(Path(__file__).parent))

import agent as voice_agent  # noqa: E402

from livekit_any_sfu import run_agent  # noqa: E402
from livekit_any_sfu.cloudflare import (  # noqa: E402
    CloudflareAdapters,
    CloudflareError,
    CloudflareTransport,
    RealtimeSFU,
)

logger = logging.getLogger("example")
HERE = Path(__file__).parent
MIC_TRACK = "mic"


class App:
    def __init__(self, sfu: RealtimeSFU, adapters: CloudflareAdapters) -> None:
        self.sfu = sfu
        self.adapters = adapters
        self.calls: dict[str, tuple[str, CloudflareTransport]] = {}  # id -> (browser session, t)
        self.tasks: set[asyncio.Task[None]] = set()

    async def publish(self, request: web.Request) -> web.Response:
        body = await request.json()
        session_id = await self.sfu.new_session()
        answer = await self.sfu.publish_tracks(
            session_id,
            body["sdp"],
            [{"location": "local", "mid": body["mid"], "trackName": MIC_TRACK}],
        )
        return web.json_response({"sessionId": session_id, "answer": answer})

    async def call(self, request: web.Request) -> web.Response:
        browser_session = (await request.json())["sessionId"]
        t = await self.adapters.connect(browser_session, MIC_TRACK)
        try:
            pulled = await self.sfu.pull_tracks(browser_session, [t.agent_track])
        except CloudflareError:
            await t.aclose()
            raise
        self.calls[t.id] = (browser_session, t)
        return web.json_response({"callId": t.id, "offer": pulled["sessionDescription"]})

    async def answer(self, request: web.Request) -> web.Response:
        body = await request.json()
        entry = self.calls.get(body["callId"])
        if entry is None:
            raise web.HTTPNotFound()
        browser_session, t = entry
        await self.sfu.renegotiate(browser_session, body["sdp"])
        task = asyncio.create_task(self._run(t))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return web.json_response({"ok": True})

    async def _run(self, t: CloudflareTransport) -> None:
        session, agent = voice_agent.build_session()
        try:
            await run_agent(session, agent, t, greeting=voice_agent.GREETING)
        except Exception:
            logger.exception("call %s failed", t.id)
        finally:
            self.calls.pop(t.id, None)
            logger.info("call %s: ended, stats %s", t.id, json.dumps(t.stats.as_dict()))

    async def stats(self, request: web.Request) -> web.Response:
        entry = self.calls.get(request.query.get("callId", ""))
        if entry is None:
            raise web.HTTPNotFound()
        return web.json_response(entry[1].stats.as_dict())

    async def hangup(self, request: web.Request) -> web.Response:
        entry = self.calls.pop((await request.json()).get("callId", ""), None)
        if entry:
            await entry[1].aclose()
        return web.json_response({"ok": True})


STATE: web.AppKey[App] = web.AppKey("state", App)


@web.middleware
async def errors(request: web.Request, handler):  # type: ignore[no-untyped-def]
    try:
        return await handler(request)
    except CloudflareError as e:
        logger.error("%s", e)
        return web.json_response({"error": str(e)}, status=502)


def make_app(sfu: RealtimeSFU, public_url: str) -> web.Application:
    adapters = CloudflareAdapters(sfu, public_url)
    state = App(sfu, adapters)
    app = web.Application(middlewares=[errors])
    adapters.add_routes(app)

    async def index(_: web.Request) -> web.FileResponse:
        return web.FileResponse(HERE / "index.html")

    app.router.add_get("/", index)
    app.router.add_post("/api/publish", state.publish)
    app.router.add_post("/api/call", state.call)
    app.router.add_post("/api/answer", state.answer)
    app.router.add_post("/api/hangup", state.hangup)
    app.router.add_get("/api/stats", state.stats)

    async def on_shutdown(_: web.Application) -> None:
        await adapters.close_all()

    app.on_shutdown.append(on_shutdown)
    app[STATE] = state
    return app


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    for name in ("CF_APP_ID", "CF_APP_SECRET", "PUBLIC_URL", "OPENAI_API_KEY"):
        if not os.environ.get(name):
            raise SystemExit(f"missing environment variable {name} (see .env.example)")
    voice_agent.prewarm()

    async def init() -> web.Application:
        http = aiohttp.ClientSession()
        sfu = RealtimeSFU(os.environ["CF_APP_ID"], os.environ["CF_APP_SECRET"], http)
        app = make_app(sfu, os.environ["PUBLIC_URL"])

        async def close_http(_: web.Application) -> None:
            await http.close()

        app.on_cleanup.append(close_http)
        return app

    # access_log=None: adapter URLs carry a token in the query string
    web.run_app(init(), port=int(os.environ.get("PORT", "8080")), access_log=None)


if __name__ == "__main__":
    main()
