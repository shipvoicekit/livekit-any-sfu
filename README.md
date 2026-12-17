<p align="center">
  <img src="https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/docs/assets/how-it-works.png" alt="livekit-any-sfu: a browser talks to a LiveKit voice agent through Cloudflare Realtime SFU, with no LiveKit server" width="100%">
</p>

<h3 align="center">Your LiveKit voice agent, on any SFU. Change one line.</h3>

<p align="center">
  <a href="https://pypi.org/project/livekit-any-sfu/"><img src="https://img.shields.io/pypi/v/livekit-any-sfu?style=flat-square&labelColor=0d1117&color=79c0ff" alt="PyPI"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-79c0ff?style=flat-square&labelColor=0d1117" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/livekit--agents-1.9.2-d2a8ff?style=flat-square&labelColor=0d1117" alt="livekit-agents 1.9.2">
  <img src="https://img.shields.io/badge/license-Apache--2.0-f2cc60?style=flat-square&labelColor=0d1117" alt="Apache-2.0 license">
  <img src="https://img.shields.io/badge/LiveKit%20server-not%20needed-7ee787?style=flat-square&labelColor=0d1117" alt="No LiveKit server needed">
</p>

LiveKit Agents expects a LiveKit server between your users and your agent. This package swaps that server for the SFU you already have. Your agent code
stays exactly as it is: `AgentServer`, `JobContext`, `AgentSession`, plugins, tools, turn
detection. Cloudflare Realtime SFU works today, and each new SFU is a small transport.

Take the [LiveKit agent starter](https://github.com/livekit-examples/agent-starter-python/blob/main/src/agent.py) and change one line:

```diff
+from livekit_any_sfu.transports import cloudflare
 ...
 if __name__ == "__main__":
-    cli.run_app(server)
+    cloudflare.run_app(server)
```

## Quickstart

```sh
pip install livekit-any-sfu livekit-plugins-openai livekit-plugins-silero python-dotenv
curl -O https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/examples/cloudflare/agent.py
export CF_APP_ID=... CF_APP_SECRET=... OPENAI_API_KEY=...   # Cloudflare > Realtime > Serverless SFU
python agent.py                                              # open the URL it prints, press Start call
```

Cloudflare has to reach your machine over https. Set `PUBLIC_URL`, or install
[cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/)
and a quick tunnel opens for you.

## Transports

| Transport | Status | How it connects |
| --- | --- | --- |
| Cloudflare Realtime SFU (Serverless SFU) | works | WebSocket adapters: the SFU streams PCM to your server and back |
| WHIP / WHEP servers (Janus, Galène, MediaMTX, SRS, Dolby) | planned | WebRTC from the agent |
| mediasoup | planned | PlainTransport RTP |
| Janus | planned | AudioBridge plain RTP |
| Vonage Video | planned | Audio Connector WebSocket |

## Measured

Browser calls through Cloudflare Realtime SFU, OpenAI STT, LLM and TTS:

| | |
| --- | --- |
| End of speech to agent speech, p50 | 1.9 s |
| Caller audio lost | 0 packets of 10,484 |
| Agent audio frames sent late | 0 |
| Longest call tested | 211 s, 12 turns, no drop |
| Calls at once (test suite) | 2, one job thread each |

The SFU adds little. Most of the turn is the batch speech-to-text and end-of-turn silence;
a streaming STT and LiveKit's turn detector are the next things to cut.

<details>
<summary><b>How a call reaches your entrypoint</b></summary>

LiveKit's `AgentServer` normally waits for a LiveKit server to dispatch a job.
`run_app` starts it the way LiveKit's console mode does, registered nowhere, and runs your
entrypoint as a job once per call, on its own thread. `ctx.job.room.name` is the call id.

Inside that job, `session.start(agent=..., room=ctx.room)` gets the call's audio in place of
the room's. Everywhere else `session.start` is LiveKit's own. This leans on LiveKit internals,
so the package pins `livekit-agents==1.9.2` and `tests/test_livekit_internals.py` fails if
they move.

For Cloudflare, each call gets two
[WebSocket adapters](https://developers.cloudflare.com/realtime/sfu/media-transport-adapters/websocket-adapter/):
egress streams the caller's mic to you as 48 kHz PCM, ingest publishes the agent's voice as a
new track the browser pulls. Agent audio goes out 20 ms at a time, 60 ms ahead, so a barge-in
cuts the agent off within about 60 ms. Between replies it sends silence, because Cloudflare
closes a quiet ingest socket.

`run_app(server, app_id=, app_secret=, public_url=, host=, port=, tunnel=, playground=)`
reads the same settings from `CF_APP_ID`, `CF_APP_SECRET`, `PUBLIC_URL` and `PORT`.
`python agent.py --help` lists them.
</details>

<details>
<summary><b>Use your own frontend</b></summary>

The bundled page at `/` is a reference client with live call stats. Any WebRTC client can
use the same JSON API:

| Request | Does |
| --- | --- |
| `POST /api/publish {sdp, mid}` -> `{sessionId, answer}` | publish the mic (one sendonly audio transceiver) |
| `POST /api/call {sessionId}` -> `{callId, offer}` | create the agent's track; answer this offer |
| `POST /api/answer {callId, sdp}` | send the answer; your entrypoint runs now |
| `GET /api/stats?callId=` | live stats: per-turn latency, packets in, frames out |
| `POST /api/hangup {callId}` | end the call |

`cloudflare.create_app(server, ...)` returns the whole thing as an aiohttp app to mount in
your own. Pass `playground=False` to drop the test page.
</details>

<details>
<summary><b>Bring your own server (advanced)</b></summary>

Skip `AgentServer` and drive a session yourself:

```python
from livekit_any_sfu import run_agent
from livekit_any_sfu.transports.cloudflare import CloudflareAdapters, RealtimeSFU

sfu = RealtimeSFU(app_id, app_secret, aiohttp_session)
adapters = CloudflareAdapters(sfu, public_url="https://bot.example.com")
adapters.add_routes(app)  # your aiohttp app, reachable at public_url

transport = await adapters.connect(caller_session_id, "mic")       # the caller's track
await sfu.pull_tracks(caller_session_id, [transport.agent_track])  # the caller hears the agent
# finish the caller's renegotiation, then:
await run_agent(session, agent, transport, greeting="Greet the caller.")
```
</details>

<details>
<summary><b>Adding a transport</b></summary>

A transport is a folder in `livekit_any_sfu/transports/` with two parts.

1. A connector that turns one call into a `Transport`:
   - `audio_input`: a `PcmAudioInput`. Call `push_pcm(pcm, seq)` as caller audio arrives, from any thread.
   - `audio_output`: a `PcmAudioOutput(send, fmt)`. It calls `send(frame)` with paced frames
     from the agent's job thread, so `send` hops to your sockets' event loop.
   - `stats` (a `CallStats`), `closed` (an `asyncio.Event`) and `aclose()`.

   Describe your SFU's audio with `PcmFormat(sample_rate, channels, frame_ms)`. The core
   resamples and mixes for the agent.
2. A thin `run_app(server)`: build your web app, call `CallRunner(server).spawn_call(call_id, transport)`
   when a call is ready, and hand the app to `livekit_any_sfu.serve.serve`.

`transports/cloudflare/` is the complete reference. Add an example in `examples/<name>/` and
tests with a fake SFU, like `tests/test_cloudflare_server.py`. Layout:

```
livekit_any_sfu/
  audio.py      PcmAudioInput, PcmAudioOutput: agent audio from and to raw PCM
  runner.py     CallRunner: your AgentServer entrypoint, once per call
  serve.py      logging, --help, public URL or quick tunnel, aiohttp
  session.py    the Transport protocol; run_agent for your own server
  stats.py      per-call stats
  transports/
    cloudflare/
```
</details>

<details>
<summary><b>What you give up vs a LiveKit server</b></summary>

- Dispatch across machines: calls run as jobs in this process.
- Room features: `room_options` (such as noise cancellation), data and text streams, RPC,
  participant attributes. They are ignored on a call, without an error.
- `livekit-sip`: telephony needs its own path.
</details>

<details>
<summary><b>Troubleshooting</b></summary>

- **`PUBLIC_URL is not set`**: Cloudflare connects to you, so it needs an https URL. Install
  cloudflared or point `PUBLIC_URL` at a tunnel or proxy that reaches `PORT`.
- **The page loads but the call never connects**: Cloudflare could not reach your
  `PUBLIC_URL` over WebSocket. Check the proxy passes WebSocket upgrades on `/cf-adapter/`.
- **The agent goes quiet mid-call**: the SFU closed a socket. The call ends and the log says
  `SFU audio socket closed, ending call`. Start a new call.
- **The first call is slow to greet**: a call right after startup can arrive before the
  warm job thread has run `setup_fnc`. Later calls start warm.
</details>

<details>
<summary><b>Develop</b></summary>

```sh
git clone https://github.com/shipvoicekit/livekit-any-sfu && cd livekit-any-sfu
uv sync --all-packages   # the package, dev tools and every example
uv run pytest            # full calls against a fake SFU, no API keys
uv run ruff check . && uv run ruff format --check .
cd examples/cloudflare && cp .env.example .env && uv run agent.py
```
</details>

## Credits

- [LiveKit Agents](https://github.com/livekit/agents) and its
  [agent starter](https://github.com/livekit-examples/agent-starter-python) by LiveKit.
- [Cloudflare Realtime SFU](https://developers.cloudflare.com/realtime/sfu/) and its WebSocket adapters by Cloudflare.

Apache-2.0. See [LICENSE](https://github.com/shipvoicekit/livekit-any-sfu/blob/main/LICENSE).
