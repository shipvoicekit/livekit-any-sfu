<p align="center">
  <img src="https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/docs/assets/components.png" alt="livekit-any-sfu components: SFU transports, audio I/O, call runner and stats between your SFU and your LiveKit agent" width="100%">
</p>

<h3 align="center">Run your LiveKit agent on any SFU. Change one line.</h3>

<p align="center">
  <a href="https://pypi.org/project/livekit-any-sfu/"><img src="https://img.shields.io/pypi/v/livekit-any-sfu?style=flat-square&labelColor=0d1117&color=79c0ff" alt="PyPI"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-79c0ff?style=flat-square&labelColor=0d1117" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/livekit--agents-1.9.x-d2a8ff?style=flat-square&labelColor=0d1117" alt="livekit-agents 1.9.x">
  <img src="https://img.shields.io/badge/transports-pluggable-7ee787?style=flat-square&labelColor=0d1117" alt="Pluggable transports">
  <img src="https://img.shields.io/badge/license-Apache--2.0-f2cc60?style=flat-square&labelColor=0d1117" alt="Apache-2.0 license">
</p>

livekit-any-sfu connects a [LiveKit Agents](https://github.com/livekit/agents) voice agent to
the media server you already run. Your agent code stays as it is: `AgentServer`,
`JobContext`, `AgentSession`, plugins, tools, turn detection. A small **transport** moves the
caller's audio between your SFU and the agent. Cloudflare Realtime SFU is the first
transport, and more are on the way.

## How it works

### A LiveKit voice agent on a phone number today

Here is the usual path for a LiveKit voice agent that answers a Twilio number:

```mermaid
flowchart LR
    P[Phone] --> T[Twilio number<br/>Elastic SIP Trunk]
    T -- SIP --> LS[LiveKit SIP<br/>inbound trunk, dispatch rule]
    LS -- caller joins as a<br/>SIP participant --> R[LiveKit server<br/>room and SFU]
    R -- agent dispatched,<br/>joins the room --> A[Your agent<br/>AgentServer, JobContext,<br/>AgentSession: STT, LLM, TTS]
```

1. Someone calls your Twilio number. Its Elastic SIP Trunk sends the call to LiveKit SIP.
2. LiveKit SIP checks the inbound trunk, and a dispatch rule creates a room for the call.
3. The caller joins that room as a SIP participant, with `sip.phoneNumber` on it.
4. LiveKit dispatches your agent to the room. Your entrypoint runs, `AgentSession` hears the
   caller's track and publishes its voice to the room, and LiveKit's SFU carries both.

### The same agent with livekit-any-sfu

Keep step 4, your agent, and move the media to the SFU you pick. With the Cloudflare
transport, a phone call goes like this:

```mermaid
flowchart LR
    P[Phone] --> T[Twilio number<br/>Dial Sip]
    T -- SIP over TLS --> CS[Cloudflare SIP dial-in]
    CS -- caller and agent<br/>tracks --> SFU[Cloudflare Realtime SFU]
    CS -- signed webhook --> S[livekit-any-sfu server<br/>in your agent.py]
    SFU -- egress adapter:<br/>caller audio --> S
    S -- ingest adapter:<br/>agent voice --> SFU
    S --> A[Your agent, unchanged<br/>AgentServer, JobContext,<br/>AgentSession: STT, LLM, TTS]
```

1. Someone calls your Twilio number. The number answers with `<Dial><Sip>` to your
   Cloudflare SIP address.
2. Cloudflare SIP dial-in sends your server a signed webhook. Your server publishes the
   agent's track and answers the call with that track mixed in for the caller.
3. The caller becomes a track in Cloudflare Realtime SFU. A WebSocket adapter streams it to
   your server, and another streams the agent's voice back.
4. Your server runs your entrypoint as a LiveKit job for the call. The caller is a SIP
   participant with `sip.phoneNumber`, as before.

Each part of the usual path has a counterpart:

| In the usual LiveKit path | With livekit-any-sfu and Cloudflare |
| --- | --- |
| Twilio Elastic SIP Trunk to LiveKit SIP | Twilio `<Dial><Sip>` to Cloudflare SIP dial-in |
| Inbound trunk and dispatch rule | Signed webhook to your server, which answers the call |
| Room on the LiveKit SFU | Tracks on Cloudflare Realtime SFU |
| Agent joins the room | Two WebSocket adapters carry the audio to and from your server |
| Job dispatched to your agent | `run_app` runs your entrypoint as a LiveKit job per call |
| `AgentSession`, plugins, tools | The same, unchanged |

A browser call takes the same path without the phone parts: the browser publishes its mic to
the SFU over WebRTC and pulls the agent's track back.

## Project structure

```
src/livekit_any_sfu/
  audio.py          PcmAudioInput, PcmAudioOutput: AgentSession audio from and to raw PCM
  runner.py         CallRunner: runs your AgentServer entrypoint as one LiveKit job per call
  serve.py          logging, --help, public URL or quick tunnel, the web server
  session.py        the Transport protocol; run_agent for driving a session yourself
  stats.py          per-call stats: turn latency, packets in, frames out
  transports/
    cloudflare/
      api.py        Cloudflare Realtime SFU API: sessions, tracks, adapters, SIP dial-in
      transport.py  one call: egress and ingest adapter sockets to and from AgentSession
      packet.py     the adapters' WebSocket framing
      server.py     run_app(server) and create_app: browser API, test page, commands
      phone.py      phone calls: SIP webhook, answering, G.711 decoding, phone-setup
      static/       the test page
examples/
  cloudflare/       agent.py (the LiveKit starter with one line changed), .env.example
tests/              full calls against a fake SFU and fake SIP API, no API keys needed
```

## What's inside

| Component | What it does |
| --- | --- |
| **Transports** (`transports/<sfu>/`) | One per SFU. A connector that turns a call into a `Transport`, plus a `run_app(server)` that replaces `cli.run_app(server)`. |
| **Audio I/O** (`PcmAudioInput`, `PcmAudioOutput`) | Raw PCM in and out of `AgentSession`: resampling and mixing, paced 20 ms frames, barge-in that cuts the agent off fast, and keepalive silence between replies. |
| **Call runner** (`CallRunner`, `serve`) | Your `AgentServer` and entrypoint, unchanged: one LiveKit job per call, each on its own thread. `serve` adds logging, `--help`, a public URL or quick tunnel, and the web server. |
| **Stats** (`CallStats`) | Per-call numbers: turn latency, packets in, frames out. |

## Transports

| Transport | Status | How it connects |
| --- | --- | --- |
| Cloudflare Realtime SFU | available | WebSocket adapters stream PCM to your server and back |
| Daily | planned | daily-python server SDK |
| WHIP / WHEP (Janus, Galène, MediaMTX, SRS, Dolby) | planned | WebRTC from the agent |
| mediasoup | planned | PlainTransport RTP |
| Janus | planned | AudioBridge plain RTP |
| Vonage Video | planned | Audio Connector WebSocket |

Want another SFU? Open an issue, or see *Adding a transport* below.

## Quickstart

Take the [LiveKit agent starter](https://github.com/livekit-examples/agent-starter-python/blob/main/src/agent.py)
and swap the runner for your SFU's transport:

```diff
+from livekit_any_sfu.transports import <sfu>
 ...
 if __name__ == "__main__":
-    cli.run_app(server)
+    <sfu>.run_app(server)
```

For Cloudflare Realtime SFU, the first transport, that is `cloudflare.run_app(server)`. To
try it:

```sh
pip install livekit-any-sfu livekit-plugins-openai livekit-plugins-silero python-dotenv
curl -O https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/examples/cloudflare/agent.py
export CF_APP_ID=... CF_APP_SECRET=... OPENAI_API_KEY=...   # Cloudflare > Realtime > Serverless SFU
python agent.py                                              # open the URL it prints, press Start call
```

Cloudflare has to reach your machine over https. Set `PUBLIC_URL`, or install
[cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/)
and a quick tunnel opens for you.

## Phone calls

A transport can take phone calls too. On Cloudflare Realtime SFU this uses its
[SIP dial-in](https://developers.cloudflare.com/realtime/sfu/features/sip/) (beta): a number at
Twilio, Telnyx or another provider sends its calls to a Cloudflare SIP address, and the same
server that answers browser calls answers them. Your `agent.py` stays the same.

```sh
python agent.py phone-setup   # creates the SIP dial-in address, saves CF_SIP_* to .env, prints the SIP URI
python agent.py start         # browser calls and phone calls
```

The path a call takes is in *How it works* above. On Twilio this is not an Elastic SIP Trunk: the number's voice setting answers with TwiML that
dials the SIP address, signing in with its username and password. Point your number at the
printed SIP URI with the SIP username and password from `.env`. On Twilio that is a TwiML Bin
with `<Dial><Sip>` (the command prints it), or the number's voice URL set to
`<PUBLIC_URL>/sip/twiml/<CF_SIP_TWIML_TOKEN>`. Each call runs your entrypoint once.
The caller shows up as a participant of kind SIP with the `sip.phoneNumber` attribute, as on
LiveKit SIP; with the voice URL, `sip.trunkPhoneNumber` is the number dialed. The server
points the SIP address's webhook at its own URL on every start, so a quick tunnel works.

Limits of the beta: inbound calls only, no DTMF keypad digits, no transfer, no dial-out, and
an SFU update can drop a live call. Caller audio is 8 kHz G.711; the transport decodes it and
detects A-law or mu-law.

Measured with a robot caller over Twilio (4 calls, 20 turns, OpenAI STT, LLM and TTS): every
turn answered, 3.1 s p50 from the end of the caller's line to the agent's voice as heard on
the phone, and 5.8 to 7.8 s from dialing to the greeting.

<details>
<summary><b>Cloudflare Realtime SFU transport: how it works and what we measured</b></summary>

<p align="center">
  <img src="https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/docs/assets/how-it-works.png" alt="A voice call through the Cloudflare transport: browser, Cloudflare Realtime SFU, WebSocket adapter, AgentSession" width="100%">
</p>

Each call gets two
[WebSocket adapters](https://developers.cloudflare.com/realtime/sfu/media-transport-adapters/websocket-adapter/):
egress streams the caller's mic to you as 48 kHz PCM, and ingest publishes the agent's voice
as a new track the browser pulls. Agent audio goes out 20 ms at a time, 60 ms ahead, so a
barge-in cuts the agent off within about 60 ms. Between replies it sends silence, because
Cloudflare closes a quiet ingest socket.

`run_app(server, app_id=, app_secret=, public_url=, host=, port=, tunnel=, playground=)`
reads the same settings from `CF_APP_ID`, `CF_APP_SECRET`, `PUBLIC_URL` and `PORT`.
`python agent.py --help` lists them.

Measured on browser calls with OpenAI STT, LLM and TTS:

| | |
| --- | --- |
| End of speech to agent speech, p50 | 1.9 s |
| Caller audio lost | 0 packets of 10,484 |
| Agent audio frames sent late | 0 |
| Longest call tested | 211 s, 12 turns, no drop |
| Calls at once (test suite) | 2, one job thread each |

The SFU adds little. Most of the turn is the batch speech-to-text and end-of-turn silence;
a streaming STT and LiveKit's turn detector are the next things to cut.
</details>

<details>
<summary><b>How a call reaches your entrypoint</b></summary>

`AgentServer` normally waits for a job dispatch. A transport's `run_app` starts it the way
LiveKit's console mode does and runs your entrypoint as a job once per call, on its own
thread. `ctx.job.room.name` is the call id.

Inside that job, `session.start(agent=..., room=ctx.room)` gets the call's audio in place of
the room's. Everywhere else `session.start` is LiveKit's own. This leans on LiveKit internals,
so the package accepts `livekit-agents>=1.9.2,<1.10`. CI runs `tests/test_livekit_internals.py`
on 1.9.2 and on the newest 1.9.x, so a LiveKit patch that moves them fails CI and gets a fix
release.
</details>

<details>
<summary><b>Use your own frontend (Cloudflare transport)</b></summary>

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

transport = await adapters.connect(caller_session_id, "mic")  # the caller's track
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
tests with a fake SFU, like `tests/test_cloudflare_server.py`. See *Project structure* for where
each part lives.
</details>

<details>
<summary><b>Room features a transport does not carry</b></summary>

- Dispatch across machines: calls run as jobs in this process.
- Room features: `room_options` (such as noise cancellation), data and text streams, RPC,
  setting participant attributes. They are ignored on a call, without an error.
- LiveKit SIP features beyond answering: dial-out, transfer and DTMF. Phone calls on the
  Cloudflare transport are inbound only.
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
