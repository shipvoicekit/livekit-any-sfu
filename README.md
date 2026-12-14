# livekit-any-sfu

Run [LiveKit Agents](https://github.com/livekit/agents) on SFUs other than LiveKit's.

Your agent code stays the same: `Agent`, `AgentSession`, STT, LLM, TTS, VAD, turn detection,
tools. Only the line that starts the session changes, and you don't run a LiveKit server.

```python
from livekit.agents import Agent, AgentSession
from livekit.plugins import openai, silero

from livekit_any_sfu import cloudflare

server = cloudflare.AgentServer()  # CF_APP_ID, CF_APP_SECRET from the environment


@server.rtc_session()
async def my_agent(ctx: cloudflare.JobContext):
    session = AgentSession(
        stt=openai.STT(), llm=openai.LLM(), tts=openai.TTS(), vad=silero.VAD.load()
    )
    await ctx.start(session, agent=Agent(instructions="You are a helpful voice assistant."))
    await session.generate_reply(instructions="Greet the user.")


if __name__ == "__main__":
    cloudflare.run_app(server)
```

`python agent.py` serves a test page. Open it, press **Start call**, and talk. Your
browser's mic goes to Cloudflare Realtime SFU, and the agent answers on its own SFU track.

Status: early. One SFU so far.

| SFU | How audio reaches the agent | Status |
| --- | --- | --- |
| Cloudflare Realtime SFU (Serverless SFU) | WebSocket adapters, the SFU dials us | working |
| WHIP / WHEP servers (Janus, Galène, MediaMTX, SRS, Dolby, ...) | WebRTC from the agent via aiortc | planned |
| mediasoup | PlainTransport RTP | planned |
| Janus | AudioBridge plain RTP / rtp_forward | planned |
| Vonage Video | Audio Connector (WebSocket) | planned |

## Install

```sh
uv add "livekit-any-sfu @ git+https://github.com/shipvoicekit/livekit-any-sfu"
# or: pip install "livekit-any-sfu @ git+https://github.com/shipvoicekit/livekit-any-sfu"
```

## Cloudflare Realtime SFU

1. In the Cloudflare dashboard, go to Realtime > Serverless SFU and create an app. Put its
   ID and secret in `CF_APP_ID` and `CF_APP_SECRET`.
2. Cloudflare connects *to* your server, so it needs a public https URL. Set `PUBLIC_URL`.
   For local development, leave it unset and install
   [cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/):
   the server then opens a quick tunnel and prints its URL.
3. `python agent.py`, then open the printed URL.

Compared with the LiveKit starter (`livekit.agents.AgentServer`):

| LiveKit | livekit-any-sfu |
| --- | --- |
| `server = AgentServer()` | `server = cloudflare.AgentServer()` |
| `@server.rtc_session()` | `@server.rtc_session()` |
| `await session.start(agent=..., room=ctx.room)` | `await ctx.start(session, agent=...)` |
| `server.setup_fnc = prewarm`, `proc.userdata` | `cloudflare.AgentServer(setup_fnc=prewarm)`, `ctx.proc.userdata` |
| `cli.run_app(server)` | `cloudflare.run_app(server)` |

`AgentSession.start()` takes a LiveKit room or nothing. `ctx.start` points the session's
audio input and output at the call, then calls `session.start(agent, **kwargs)` for you.

Settings come from the environment, and keyword arguments override them:
`AgentServer(app_id=, app_secret=, public_url=, host=, port=, playground=, tunnel=, setup_fnc=)`.

`JobContext` also has `ctx.call_id`, `ctx.stats`, `ctx.add_shutdown_callback(fn)` and
`await ctx.shutdown()`.

### Your own frontend

The bundled page (`playground=True`) is a reference client. Any WebRTC client can use
the same HTTP API:

| Request | Does |
| --- | --- |
| `POST /api/publish {sdp, mid}` -> `{sessionId, answer}` | publish the mic (one sendonly audio transceiver) |
| `POST /api/call {sessionId}` -> `{callId, offer}` | create the agent; answer this offer |
| `POST /api/answer {callId, sdp}` | send the answer; your entrypoint runs now |
| `GET /api/stats?callId=` | live call stats |
| `POST /api/hangup {callId}` | end the call |

### How it works

The server creates two Cloudflare
[WebSocket adapters](https://developers.cloudflare.com/realtime/sfu/media-transport-adapters/websocket-adapter/)
per call. Egress streams the caller's mic to the server as 48 kHz PCM. Ingest publishes the
agent's speech as a new track, which the browser pulls. Agent audio goes out in 20 ms frames,
60 ms ahead of real time, so a barge-in cuts the agent off within about 60 ms. Between
replies the server sends silence, because Cloudflare closes an ingest socket that goes
quiet. If either socket closes anyway, the call ends cleanly.

```
browser mic ──WebRTC──> Cloudflare SFU ──egress adapter (PCM)──> AgentSession input
browser     <──WebRTC── Cloudflare SFU <──ingest adapter (PCM)── AgentSession output
```

## Examples

Each example is a small uv project in `examples/`.

| Example | What it shows |
| --- | --- |
| [`examples/cloudflare`](examples/cloudflare) | browser voice call on Cloudflare Realtime SFU |

## Metrics

`ctx.stats` (or `GET /api/stats`, and the server log when a call ends) gives, per call:

- `turns`: LiveKit's own per-turn timings (`e2e_latency`, `end_of_turn_delay`,
  `transcription_delay`, `llm_node_ttft`, `tts_node_ttfb`) with p50 and p95
- `inbound`: caller audio from the SFU (packets, missing packets, jitter, longest gap)
- `outbound`: agent audio to the SFU (frames, late frames, interruptions, send time)

The bundled page shows these live, next to the browser's own WebRTC stats.

## Advanced: bring your own server

If you already run a web server, use the lower-level pieces directly:

```python
from livekit_any_sfu import run_agent
from livekit_any_sfu.cloudflare import CloudflareAdapters, RealtimeSFU

sfu = RealtimeSFU(app_id, app_secret, aiohttp_session)
adapters = CloudflareAdapters(sfu, public_url="https://bot.example.com")
adapters.add_routes(app)  # your aiohttp app; or route GET /cf-adapter/{call_id}/{direction}
                          # to adapters.handle

transport = await adapters.connect(caller_session_id, "mic")    # caller's published track
await sfu.pull_tracks(caller_session_id, [transport.agent_track])  # caller hears the agent
# ... finish the caller's renegotiation, then:
await run_agent(session, agent, transport, greeting="Greet the caller.")
```

### Writing a connector for another SFU

A transport has five parts (see `livekit_any_sfu.Transport`):

- `audio_input`: a `PcmAudioInput`. Call `push_pcm(pcm, seq)` with caller audio as it arrives.
- `audio_output`: a `PcmAudioOutput(send, fmt)`. It calls `send(frame)` with paced PCM frames.
- `stats`: a `CallStats`.
- `closed`: an `asyncio.Event`, set when the SFU side goes away.
- `aclose()`: closes the transport.

`PcmFormat(sample_rate, channels, frame_ms)` describes the format your SFU uses. The core
handles resampling and channel mixing to and from the agent. `start_session`,
`wait_for_end` and `run_agent` connect the transport to an `AgentSession`.

## What you give up vs a LiveKit server

- Worker dispatch: calls run in this process. There is no LiveKit job routing or load balancing.
- Room features: data channels, participant attributes, RPC and text streams.
- `livekit-sip`: telephony needs its own path.

## Develop

```sh
uv sync --all-packages     # the package, dev tools and every example
uv run pytest
uv run ruff check . && uv run ruff format --check .
```

The tests run full calls against a fake SFU that dials the adapter sockets the way
Cloudflare does. They use a real `AgentSession` and need no API keys.

## License

Apache-2.0. See [LICENSE](LICENSE).
