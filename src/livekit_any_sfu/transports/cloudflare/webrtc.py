"""Experimental: the agent as a WebRTC peer of Cloudflare Realtime SFU (``CF_TRANSPORT=webrtc``).

The default transport hears and speaks through Cloudflare's WebSocket adapters: Cloudflare
does the WebRTC and sends the agent plain PCM. This one does the WebRTC itself, with
aiortc, like a browser would: one session per call, the agent's audio pushed as a local
track and the caller's microphone pulled as a remote one. It exists to measure the two
against each other; install it with the ``webrtc`` extra.

Per call, following the Sessions and Tracks API:

1. ``sessions/new`` for the agent's PeerConnection.
2. ``tracks/new`` with our offer and a local ``agent-<id>`` track: Cloudflare answers.
3. ``tracks/new`` with the caller's track as remote: Cloudflare sends an offer
   (``requiresImmediateRenegotiation``), we answer with ``renegotiate``.

The browser then pulls ``agent-<id>`` from the agent's session, exactly as it pulls the
WebSocket adapter's track today.
"""

from __future__ import annotations

import asyncio
import fractions
import logging
import secrets
import time
from typing import Any

from aiohttp import web

from ...audio import PcmAudioInput, PcmAudioOutput
from ...stats import CallStats
from .api import CloudflareError, RealtimeSFU
from .transport import WIRE_FORMAT

logger = logging.getLogger("livekit_any_sfu.cloudflare.webrtc")

STUN = "stun:stun.cloudflare.com:3478"
CALLER_GONE_S = 5.0  # browsers send audio packets even in silence
OUT_QUEUE_FRAMES = 25  # 500 ms; the output paces itself a few frames ahead, so this is slack


def _aiortc() -> Any:
    try:
        import aiortc
    except ImportError as e:  # pragma: no cover
        raise RuntimeError(
            "CF_TRANSPORT=webrtc needs aiortc: pip install 'livekit-any-sfu[webrtc]'"
        ) from e
    return aiortc


def _agent_track() -> Any:
    """An aiortc audio track fed with the agent's PCM, sent 20 ms at a time on a clock."""
    aiortc = _aiortc()
    import av

    class AgentTrack(aiortc.MediaStreamTrack):
        kind = "audio"

        def __init__(self) -> None:
            super().__init__()
            self.queue: asyncio.Queue[bytes] = asyncio.Queue(OUT_QUEUE_FRAMES)
            self.pts = 0
            self.silence = bytes(WIRE_FORMAT.frame_bytes)
            self.started: float | None = None

        async def recv(self) -> Any:
            n = WIRE_FORMAT.frame_samples
            if self.started is None:
                self.started = time.monotonic()
            due = self.started + self.pts / WIRE_FORMAT.sample_rate
            try:  # the agent's next frame, or silence if it has none by then
                wait = max(due - time.monotonic(), 0) + 0.005
                pcm = await asyncio.wait_for(self.queue.get(), wait)
            except asyncio.TimeoutError:
                pcm = self.silence
            wait = due - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            frame = av.AudioFrame(format="s16", layout="stereo", samples=n)
            frame.planes[0].update(pcm)
            frame.sample_rate = WIRE_FORMAT.sample_rate
            frame.pts = self.pts
            frame.time_base = fractions.Fraction(1, WIRE_FORMAT.sample_rate)
            self.pts += n
            return frame

    return AgentTrack()


class WebRTCTransport:
    """One call: the agent's own PeerConnection to the SFU."""

    def __init__(self, sfu: RealtimeSFU, *, keepalive: bool = True) -> None:
        self.id = secrets.token_hex(8)
        self.sfu = sfu
        self.stats = CallStats()
        self.closed = asyncio.Event()
        self.agent_track: dict[str, str] | None = None
        self.session_id = ""
        self._loop = asyncio.get_running_loop()
        self._seq = 0
        self._reader: asyncio.Task[None] | None = None
        aiortc = _aiortc()
        self.pc = aiortc.RTCPeerConnection(
            aiortc.RTCConfiguration(iceServers=[aiortc.RTCIceServer(urls=STUN)])
        )
        self.out = _agent_track()
        self.audio_input = PcmAudioInput(WIRE_FORMAT, stats=self.stats.inbound, label="CF-WebRTC")
        self.audio_output = PcmAudioOutput(
            self._send,
            WIRE_FORMAT,
            stats=self.stats.outbound,
            keepalive=keepalive,
            label="CF-WebRTC",
            on_disconnected=self._lost,
        )

        @self.pc.on("track")
        def _on_track(track: Any) -> None:
            if track.kind == "audio":
                self._reader = asyncio.ensure_future(self._read(track))

        @self.pc.on("connectionstatechange")
        def _on_state() -> None:
            state = self.pc.connectionState
            logger.info("call %s: peer connection %s", self.id, state)
            if state in ("failed", "closed"):
                self._lost()

    async def _read(self, track: Any) -> None:
        from aiortc.mediastreams import MediaStreamError

        try:
            while True:
                # a caller who left without hanging up stops sending: no audio is the end
                frame = await asyncio.wait_for(track.recv(), CALLER_GONE_S)
                if frame.format.name != "s16" or frame.layout.name != "stereo":
                    continue  # aiortc's Opus decoder gives 48 kHz s16 stereo
                self._seq = (self._seq + 1) & 0xFFFFFFFF
                self.audio_input.push_pcm(
                    bytes(frame.planes[0])[: WIRE_FORMAT.frame_bytes], self._seq
                )
        except (MediaStreamError, asyncio.TimeoutError):
            logger.info("call %s: caller audio ended", self.id)
            self._lost()

    async def _send(self, pcm: bytes) -> None:
        if asyncio.get_running_loop() is not self._loop:
            fut = asyncio.run_coroutine_threadsafe(self._send(pcm), self._loop)
            await asyncio.wrap_future(fut)
            return
        if self.closed.is_set():
            raise ConnectionError("peer connection closed")
        # never block: if the sender stalls (connection gone), drop the oldest frame
        q = self.out.queue
        if q.full():
            q.get_nowait()
        q.put_nowait(pcm)

    def _lost(self) -> None:
        try:
            same_loop = asyncio.get_running_loop() is self._loop
        except RuntimeError:
            same_loop = False
        if not same_loop:
            self._loop.call_soon_threadsafe(self._lost)
            return
        if not self.closed.is_set():
            logger.warning("call %s: peer connection lost, ending call", self.id)
            self.closed.set()

    async def _gathered(self) -> None:
        while self.pc.iceGatheringState != "complete":
            await asyncio.sleep(0.01)

    async def connect(self, caller_session: str, caller_track: str) -> None:
        name = f"agent-{self.id}"
        self.session_id = await self.sfu.new_session()
        # 1. push the agent's track: our offer, Cloudflare's answer
        tx = self.pc.addTransceiver(self.out, direction="sendonly")
        await self.pc.setLocalDescription(await self.pc.createOffer())
        await self._gathered()
        answer = await self.sfu.publish_tracks(
            self.session_id,
            self.pc.localDescription.sdp,
            [{"location": "local", "mid": tx.mid, "trackName": name}],
        )
        await self.pc.setRemoteDescription(_desc(answer))
        # 2. pull the caller's microphone: Cloudflare's offer, our answer
        pulled = await self.sfu.pull_tracks(
            self.session_id,
            [{"location": "remote", "sessionId": caller_session, "trackName": caller_track}],
        )
        if pulled.get("requiresImmediateRenegotiation"):
            await self.pc.setRemoteDescription(_desc(pulled["sessionDescription"]))
            await self.pc.setLocalDescription(await self.pc.createAnswer())
            await self._gathered()
            await self.sfu.renegotiate(self.session_id, self.pc.localDescription.sdp)
        self.agent_track = {"location": "remote", "sessionId": self.session_id, "trackName": name}

    async def aclose(self) -> None:
        self.closed.set()
        if self._reader is not None:
            self._reader.cancel()
        self.audio_input.close()
        await self.audio_output.aclose()
        self.out.stop()
        try:
            await asyncio.wait_for(self.pc.close(), 5)
        except asyncio.TimeoutError:
            logger.warning("call %s: peer connection did not close in 5 s", self.id)


def _desc(d: dict) -> Any:
    return _aiortc().RTCSessionDescription(sdp=d["sdp"], type=d["type"])


class CloudflareWebRTC:
    """Drop-in for ``CloudflareAdapters`` in the test page's call flow."""

    def __init__(self, sfu: RealtimeSFU, *, keepalive: bool = True) -> None:
        self.sfu = sfu
        self.keepalive = keepalive
        self.transports: dict[str, WebRTCTransport] = {}

    def add_routes(self, app: web.Application) -> None:  # nothing to serve
        pass

    async def connect(
        self, session_id: str, track_name: str, *, agent_track_name: str | None = None
    ) -> WebRTCTransport:
        t = WebRTCTransport(self.sfu, keepalive=self.keepalive)
        self.transports[t.id] = t
        try:
            await t.connect(session_id, track_name)
        except (CloudflareError, asyncio.TimeoutError):
            await t.aclose()
            self.transports.pop(t.id, None)
            raise
        asyncio.ensure_future(self._forget_when_closed(t))
        return t

    async def handle(self, request: web.Request) -> web.StreamResponse:
        raise web.HTTPNotFound()

    async def close_all(self) -> None:
        for t in list(self.transports.values()):
            await t.aclose()

    async def _forget_when_closed(self, t: WebRTCTransport) -> None:
        await t.closed.wait()
        self.transports.pop(t.id, None)
