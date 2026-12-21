# Architecture

Everything runs in the one Python process you start with `python agent.py`. Inside it:

- **A transport** talks to one SFU. Today: Cloudflare Realtime SFU and Daily.
- **Audio I/O** turns the SFU's PCM into the audio input and output an `AgentSession` reads
  and writes, the way LiveKit's own room I/O does.
- **The call runner** starts your `AgentServer` in this process and runs your entrypoint once
  per call, as a LiveKit job, with the caller as the job's remote participant.
- **Stats** record how the audio arrived and left, next to LiveKit Agents' own per-turn
  latency. See [Call stats](call-stats.md).

Inside the job, `session.start(agent=..., room=ctx.room)` works as before. There is no
LiveKit room behind `ctx.room`: room features such as noise cancellation, data streams and
RPC are ignored on a call.

The transports differ in how the audio gets from the SFU to that process. There are three
ways today.

## Cloudflare with WebSocket adapters

The default on Cloudflare (`CF_TRANSPORT=ws`). The browser sends its microphone to the SFU
over WebRTC. Your server creates the call through Cloudflare's REST API, and Cloudflare then
dials two WebSockets on your server: one carries the caller's audio in, the other the
agent's voice out.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/cloudflare-websocket-dark.png">
  <img src="../assets/diagrams/cloudflare-websocket.png" alt="The browser sends WebRTC audio to Cloudflare Realtime SFU. Your server uses Cloudflare's REST API, and Cloudflare dials the server's /cf-adapter/ WebSockets over a public https URL, carrying 48 kHz PCM both ways." width="1000">
</picture>

- Cloudflare decodes Opus and sends 48 kHz stereo 16-bit PCM in 20 ms frames, wrapped in its
  adapter packets.
- Cloudflare has to reach your server, so it needs a public https URL: `PUBLIC_URL`, or a
  cloudflared quick tunnel that starts for you.
- Phone calls run this way too.

## Cloudflare with WebRTC

With `CF_TRANSPORT=webrtc` the agent joins the SFU as a WebRTC peer itself (aiortc). It
opens its own session, publishes its voice and pulls the caller's track, all over REST it
calls out to.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/cloudflare-webrtc-dark.png">
  <img src="../assets/diagrams/cloudflare-webrtc.png" alt="The browser and the agent are both WebRTC peers of Cloudflare Realtime SFU. The agent creates its session and tracks over REST and exchanges Opus over UDP, so no public URL is needed." width="1000">
</picture>

- Audio travels as Opus over UDP, about 1/40th of the PCM bandwidth.
- Nothing has to reach your server, so there is no public URL and no tunnel.
- It needs `pip install "livekit-any-sfu[webrtc]"` and Python 3.12 or newer. Phone calls
  work on it too: the agent pulls the caller's phone track and decodes it, and the webhook
  that announces each call still needs a public URL. See [Compare](compare.md) for the
  measurements.

## Daily

The agent joins a Daily room as a participant with daily-python, a full WebRTC client in
your process.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/daily-dark.png">
  <img src="../assets/diagrams/daily.png" alt="The agent creates a private Daily room and tokens over REST, joins it as a WebRTC participant, and prints a link with a guest token. The browser opens the link and joins the same room." width="1000">
</picture>

- `run_app` creates a private room and two tokens (one for the agent, one for a guest) over
  Daily's REST API, joins, and prints the link with the guest token.
- The caller's audio arrives as 16 kHz mono PCM every 20 ms. The agent's voice goes out as
  its microphone track at 24 kHz mono.
- Everything connects out to Daily, so browser calls need no public URL. Phone calls do, for
  Twilio.

## Phone calls

A phone call is a caller like any other: one job, with the caller as a remote participant
of kind SIP and the same attributes LiveKit SIP sets.

| Attribute | |
| --- | --- |
| `sip.phoneNumber` | the caller's number |
| `sip.trunkPhoneNumber` | the number they called (Daily, and Cloudflare through the voice URL) |

So code like this works unchanged:

```python
participant = await ctx.wait_for_participant()
if participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP:
    number = participant.attributes.get("sip.phoneNumber")
```

How the call reaches the SFU is on [Phone calls on Cloudflare](phone-cloudflare.md) and
[Phone calls on Daily](phone-daily.md).
