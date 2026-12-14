# livekit-any-sfu

Run [LiveKit Agents](https://github.com/livekit/agents) on SFUs other than LiveKit's.

Take a LiveKit agent, such as the
[agent starter](https://github.com/livekit-examples/agent-starter-python/blob/main/src/agent.py),
and change one line:

```diff
+from livekit_any_sfu.transports import cloudflare
 ...
 if __name__ == "__main__":
-    cli.run_app(server)
+    cloudflare.run_app(server)
```

Everything else stays LiveKit's own: `AgentServer`, `@server.rtc_session`,
`server.setup_fnc`, `JobContext`, `AgentSession`, `session.start(agent=..., room=ctx.room)`,
`ctx.connect()`, tools, plugins and turn detection. You don't run a LiveKit server.

`python agent.py` serves a test page. Open it, press **Start call**, and talk. Your
browser's mic goes to Cloudflare Realtime SFU, and the agent answers on its own SFU track.
See [`examples/cloudflare/agent.py`](examples/cloudflare/agent.py).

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

Settings come from the environment, and keyword arguments override them:
`cloudflare.run_app(server, app_id=, app_secret=, public_url=, host=, port=, tunnel=, playground=)`.
`cloudflare.create_app(server, ...)` returns the same server as an aiohttp app, to mount
in your own.

### How a call runs your entrypoint

LiveKit's `AgentServer` normally waits for a LiveKit server to dispatch a job. `run_app`
starts it the way LiveKit's console mode does, without registering anywhere, and runs your
entrypoint as a job once per call (one job thread per call, so calls run side by side).
`ctx.job.room.name` is the call id.

Inside that job, `session.start(agent=..., room=ctx.room)` is wrapped: the session gets
the call's audio in place of the room's, and starts with everything else you passed.
Anywhere else, `session.start` is LiveKit's own. Because this relies on LiveKit internals,
the package pins `livekit-agents==1.9.2`, and `tests/test_livekit_internals.py` fails if
they change.

Room-only options are ignored on a call: `room_options` (such as noise cancellation),
data and text streams, RPC, participant attributes and SIP.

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

`GET /api/stats?callId=` (and the server log when a call ends) gives, per call:

- `turns`: LiveKit's own per-turn timings (`e2e_latency`, `end_of_turn_delay`,
  `transcription_delay`, `llm_node_ttft`, `tts_node_ttfb`) with p50 and p95
- `inbound`: caller audio from the SFU (packets, missing packets, jitter, longest gap)
- `outbound`: agent audio to the SFU (frames, late frames, interruptions, send time)

The bundled page shows these live, next to the browser's own WebRTC stats.

## Advanced: bring your own server

If you already run a web server, use the lower-level pieces directly:

```python
from livekit_any_sfu import run_agent
from livekit_any_sfu.transports.cloudflare import CloudflareAdapters, RealtimeSFU

sfu = RealtimeSFU(app_id, app_secret, aiohttp_session)
adapters = CloudflareAdapters(sfu, public_url="https://bot.example.com")
adapters.add_routes(app)  # your aiohttp app; or route GET /cf-adapter/{call_id}/{direction}
# to adapters.handle

transport = await adapters.connect(caller_session_id, "mic")  # caller's published track
await sfu.pull_tracks(caller_session_id, [transport.agent_track])  # caller hears the agent
# ... finish the caller's renegotiation, then:
await run_agent(session, agent, transport, greeting="Greet the caller.")
```

## Layout

```
livekit_any_sfu/
  audio.py      PcmAudioInput / PcmAudioOutput: AgentSession audio from and to raw PCM
  session.py    the Transport protocol; attach / run_agent for your own server
  runner.py     CallRunner: runs a LiveKit AgentServer entrypoint once per call
  serve.py      serve(): logging, --help, public URL / quick tunnel, aiohttp
  stats.py      per-call stats
  transports/
    cloudflare/ connector (api, packet, transport) and run_app / create_app (server.py)
```

## Adding a transport

A transport is a subpackage of `livekit_any_sfu/transports/` with two parts.

1. **A connector** that turns one call into a `Transport` (see `livekit_any_sfu.Transport`):
   - `audio_input`: a `PcmAudioInput`. Call `push_pcm(pcm, seq)` with caller audio as it
     arrives, from any thread.
   - `audio_output`: a `PcmAudioOutput(send, fmt)`. It calls `send(frame)` with paced PCM
     frames from the agent's job thread, so `send` must hop to your sockets' event loop
     (see `CloudflareTransport._send`).
   - `stats`: a `CallStats`.
   - `closed`: an `asyncio.Event`, set when the SFU side goes away.
   - `aclose()`: closes the transport.

   `PcmFormat(sample_rate, channels, frame_ms)` describes your SFU's PCM. The core
   resamples and mixes to and from the agent.

2. **A thin `run_app(server)`** that builds the transport's web app and hands it to
   `livekit_any_sfu.serve.serve`. When a call is ready, call
   `CallRunner(server).spawn_call(call_id, transport)`. The runner runs the user's
   entrypoint, gives the session the call's audio, and ends the job when the call closes
   (or closes the call when the job ends). `transports/cloudflare/server.py` is a complete
   example.

Add an example under `examples/<transport>/` and tests with a fake SFU, like
`tests/test_cloudflare_server.py`.

## What you give up vs a LiveKit server

- Worker dispatch: calls run as jobs in this process. There is no LiveKit job routing or
  load balancing across machines.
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
