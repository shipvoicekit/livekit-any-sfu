"""cloudflare.AgentServer end to end: the browser API, a fake SFU that dials the adapter
sockets like Cloudflare, and a real AgentSession in the user's entrypoint."""

import asyncio

import aiohttp
import numpy as np
import pytest
from aiohttp.test_utils import TestClient, TestServer
from livekit import rtc
from livekit.agents import Agent, AgentSession

from livekit_any_sfu import cloudflare
from livekit_any_sfu.cloudflare import WIRE_FORMAT, packet

PUBLIC = "https://public.example"


class FakeSFU:
    def __init__(self) -> None:
        self.http = aiohttp.ClientSession()
        self.base = ""
        self.ingest_ws: aiohttp.ClientWebSocketResponse | None = None
        self.egress_ws: aiohttp.ClientWebSocketResponse | None = None
        self.closed: list[str] = []
        self.renegotiated = False

    def _local(self, endpoint: str) -> str:
        return endpoint.replace(PUBLIC.replace("https", "wss"), self.base)

    async def new_session(self) -> str:
        return "browser-session"

    async def publish_tracks(self, session_id, offer_sdp, tracks):
        assert tracks == [{"location": "local", "mid": "0", "trackName": "mic"}]
        return {"type": "answer", "sdp": "v=0 answer"}

    async def pull_tracks(self, session_id, tracks):
        assert tracks[0]["sessionId"] == "agent-session"
        return {"sessionDescription": {"type": "offer", "sdp": "v=0 offer"}}

    async def renegotiate(self, session_id, answer_sdp):
        self.renegotiated = True

    async def adapter_ingest(self, track_name, endpoint):
        self.ingest_ws = await self.http.ws_connect(self._local(endpoint))
        return "ingest-adapter", "agent-session"

    async def adapter_egress(self, session_id, track_name, endpoint):
        assert (session_id, track_name) == ("browser-session", "mic")
        self.egress_ws = await self.http.ws_connect(self._local(endpoint))
        return "egress-adapter"

    async def close_adapters(self, ids):
        self.closed += ids
        for ws in (self.ingest_ws, self.egress_ws):
            if ws is not None:
                await ws.close()


def tone(seconds: float, channels: int) -> bytes:
    n = int(seconds * 48000)
    mono = (np.sin(np.arange(n) * 2 * np.pi * 300 / 48000) * 8000).astype("<i2")
    return (np.repeat(mono, channels) if channels == 2 else mono).tobytes()


@pytest.fixture
async def env():
    events: dict = {"contexts": [], "shutdown": 0, "setup": 0}

    def prewarm(proc: cloudflare.JobProcess) -> None:
        events["setup"] += 1
        proc.userdata["ready"] = True

    server = cloudflare.AgentServer(public_url=PUBLIC, setup_fnc=prewarm)

    @server.rtc_session()
    async def entrypoint(ctx: cloudflare.JobContext):
        assert ctx.proc.userdata["ready"]
        ctx.add_shutdown_callback(lambda: events.__setitem__("shutdown", events["shutdown"] + 1))
        events["contexts"].append(ctx)
        # no STT/LLM/TTS: speech comes from session.say(audio=...), so no API keys
        await ctx.start(AgentSession(), agent=Agent(instructions="test"))

    sfu = FakeSFU()
    client = TestClient(TestServer(server.make_app(sfu)))
    await client.start_server()
    sfu.base = str(client.make_url("")).rstrip("/").replace("http://", "ws://")
    yield client, sfu, server, events
    await client.close()
    await sfu.http.close()


async def start_call(client) -> str:
    r = await client.post("/api/publish", json={"sdp": "v=0 offer", "mid": "0"})
    assert r.status == 200
    session_id = (await r.json())["sessionId"]
    r = await client.post("/api/call", json={"sessionId": session_id})
    assert r.status == 200, await r.text()
    body = await r.json()
    assert body["offer"]["type"] == "offer"
    assert "?t=" not in str(body)  # adapter tokens stay server-side
    r = await client.post("/api/answer", json={"callId": body["callId"], "sdp": "v=0 answer"})
    assert r.status == 200
    return body["callId"]


async def wait_for(cond, timeout=3.0):
    for _ in range(int(timeout / 0.02)):
        if cond():
            return
        await asyncio.sleep(0.02)
    raise AssertionError("condition not met")


async def test_page_is_served(env):
    client, *_ = env
    r = await client.get("/")
    assert r.status == 200 and "Start call" in await r.text()


async def test_full_call(env):
    client, sfu, server, events = env
    call_id = await start_call(client)
    assert sfu.renegotiated and events["setup"] == 1
    await wait_for(lambda: events["contexts"] and events["contexts"][0].session is not None)
    ctx = events["contexts"][0]
    assert ctx.call_id == call_id

    # caller audio reaches the session's input
    pcm = tone(0.4, channels=2)
    fb = WIRE_FORMAT.frame_bytes
    for i in range(0, len(pcm), fb):
        await sfu.egress_ws.send_bytes(
            packet.encode(packet.Packet(payload=pcm[i : i + fb], sequence_number=i // fb + 1))
        )
    await wait_for(lambda: ctx.stats.inbound.packets == 20)

    # session speech leaves through the ingest socket
    received: list[bytes] = []

    async def read_ingest():
        async for msg in sfu.ingest_ws:
            received.append(packet.decode(msg.data).payload)

    reader = asyncio.create_task(read_ingest())

    async def speech():
        yield rtc.AudioFrame(
            data=tone(0.6, 1), sample_rate=48000, num_channels=1, samples_per_channel=28800
        )

    handle = ctx.session.say("hello", audio=speech(), add_to_chat_ctx=False)
    await asyncio.wait_for(handle.wait_for_playout(), 5)
    await asyncio.sleep(0.1)
    assert 28 <= len([p for p in received if any(p)]) <= 32

    r = await client.get(f"/api/stats?callId={call_id}")
    stats = await r.json()
    assert stats["inbound"]["packets"] == 20 and stats["outbound"]["frames"] >= 28

    r = await client.post("/api/hangup", json={"callId": call_id})
    assert r.status == 200
    await wait_for(lambda: events["shutdown"] == 1)
    reader.cancel()
    assert sorted(sfu.closed) == ["egress-adapter", "ingest-adapter"]
    assert (await client.get(f"/api/stats?callId={call_id}")).status == 404


async def test_sfu_dropping_agent_audio_ends_call(env):
    client, sfu, server, events = env
    await start_call(client)
    await wait_for(lambda: events["contexts"] and events["contexts"][0].session is not None)
    await sfu.ingest_ws.close()
    await wait_for(lambda: events["shutdown"] == 1)
    assert sorted(sfu.closed) == ["egress-adapter", "ingest-adapter"]


async def test_unknown_call_is_rejected(env):
    client, *_ = env
    r = await client.post("/api/answer", json={"callId": "nope", "sdp": "x"})
    assert r.status == 404
    r = await client.get("/cf-adapter/nope/in?t=x")
    assert r.status == 403
