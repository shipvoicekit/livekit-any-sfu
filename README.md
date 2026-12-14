# livekit-any-sfu

Run [LiveKit Agents](https://github.com/livekit/agents) on SFUs other than LiveKit's.

A LiveKit Agents `AgentSession` does not need a LiveKit room. It reads caller audio from
`session.input.audio` and writes speech to `session.output.audio`. In a room, RoomIO fills
those two slots. This package fills them for other SFUs, so your agent code (STT, LLM, TTS,
VAD, turn detection, tools) stays exactly as it is.

```
caller ──WebRTC──> any SFU ──PCM──> PcmAudioInput  ──> AgentSession
caller <──WebRTC── any SFU <──PCM── PcmAudioOutput <── AgentSession
                            └─ connector ─┘
```

Status: early. One connector so far.

| SFU | How audio reaches the agent | Status |
| --- | --- | --- |
| Cloudflare Realtime SFU (Serverless SFU) | WebSocket adapters, the SFU dials us | working |
| WHIP / WHEP servers (Janus, Galène, MediaMTX, SRS, Dolby, ...) | WebRTC from the agent via aiortc | planned |
| mediasoup | PlainTransport RTP | planned |
| Janus | AudioBridge plain RTP / rtp_forward | planned |
| Vonage Video | Audio Connector (WebSocket) | planned |

## Install

```sh
pip install "livekit-any-sfu @ git+https://github.com/shipvoicekit/livekit-any-sfu"
```

## Cloudflare Realtime SFU

```python
from livekit.agents import Agent, AgentSession
from livekit_any_sfu import run_agent
from livekit_any_sfu.cloudflare import CloudflareAdapters, RealtimeSFU

sfu = RealtimeSFU(app_id, app_secret, aiohttp_session)
adapters = CloudflareAdapters(sfu, public_url="https://bot.example.com")
adapters.add_routes(app)  # your aiohttp app, reachable at public_url (the SFU dials it)

# caller published their mic as track "mic" in Cloudflare session `caller_session`
transport = await adapters.connect(caller_session, "mic")
await sfu.pull_tracks(caller_session, [transport.agent_track])  # caller hears the agent
# ... complete the caller's renegotiation, then:
await run_agent(session, agent, transport, greeting="Greet the caller.")
```

`connect` creates two [WebSocket adapters](https://developers.cloudflare.com/realtime/sfu/media-transport-adapters/websocket-adapter/):
egress streams the caller's track to us as 48 kHz stereo PCM, ingest publishes what we
send as a new track. Agent audio goes out in 20 ms frames, 60 ms ahead of real time, so
barge-in cuts speech within about 60 ms. Between utterances the output sends silence:
Cloudflare closes an ingest socket that goes quiet. If either socket closes anyway, the
call ends instead of leaving a caller who can no longer hear the agent.

### Example: browser call

`examples/cloudflare_web` is a complete page + server: the browser publishes its mic to
Cloudflare, the agent answers on a new track, and the page shows live latency and audio
stats.

```sh
uv sync
cloudflared tunnel --url http://localhost:8080   # note the https://....trycloudflare.com URL
cp .env.example .env                              # CF_APP_ID, CF_APP_SECRET, OPENAI_API_KEY,
                                                  # PUBLIC_URL = that tunnel URL
set -a; source .env; set +a
uv run python examples/cloudflare_web/server.py
```

Open `PUBLIC_URL` in Chrome and press **Start call**.

## Writing a connector

A transport is four things (see `livekit_any_sfu.session.Transport`):

- `audio_input`: a `PcmAudioInput`; call `push_pcm(pcm, seq)` with caller audio as it arrives
- `audio_output`: a `PcmAudioOutput(send, fmt)`; it calls `send(frame)` with paced PCM frames
- `stats`: a `CallStats`, filled by the two above and by `run_agent`
- `closed`: an `asyncio.Event` set when the SFU side goes away, and `aclose()`

`PcmFormat(sample_rate, channels, frame_ms)` describes what your SFU speaks; resampling and
channel mixing to and from the agent happen in the core.

## Metrics

`transport.stats.as_dict()` gives, per call:

- `turns`: LiveKit's own per-turn timings (`e2e_latency`, `end_of_turn_delay`,
  `transcription_delay`, `llm_node_ttft`, `tts_node_ttfb`) with p50 / p95
- `inbound`: caller audio from the SFU (packets, missing packets, jitter, longest gap)
- `outbound`: agent audio to the SFU (frames, late frames, interruptions, send time)

## What you give up vs a LiveKit server

- Worker dispatch: you run sessions in your own process; no `AgentServer` job routing.
- Room features: data channels, participant attributes, RPC, text streams.
- `livekit-sip`: telephony needs its own path (WebSocket media streams, SIP/RTP).

## Tests

```sh
uv run pytest
```

The Cloudflare test runs a whole call against a fake SFU that dials the adapter sockets the
way Cloudflare does, with a real `AgentSession`, and no API keys.
