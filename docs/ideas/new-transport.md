# A new transport: WHIP, Janus or Vonage

**Transport:** yours. **Difficulty:** Advanced.

## The problem

The package runs LiveKit agents on Cloudflare and Daily. Teams on other media servers
(a WHIP endpoint, Janus, Vonage Video, mediasoup) want the same thing: keep their media
server, run an unchanged LiveKit agent on it.

## How it fits together

![Your SFU sends the caller's audio to a new transport, which pushes PCM into the package's audio input; the agent's speech comes back as PCM through the audio output and the transport sends it to the SFU](../assets/ideas/new-transport.png)

A transport only moves audio. Everything else (running the entrypoint as a LiveKit job,
resampling, pacing, barge-in, stats) is already in the package.

1. Get the caller's audio out of your SFU as PCM: a WebSocket, a WebRTC client in Python, or
   a media bridge.
2. Push it into a `PcmAudioInput` with `push_pcm(pcm)`.
3. Give a `PcmAudioOutput` a `send(frame)` function that writes the agent's speech back to
   the SFU, one fixed-size PCM frame at a time.
4. For each call, hand the transport to `CallRunner(server).spawn_call(call_id, transport)`.
5. Wrap it in a `run_app(server)` like the other transports.

## Parts of the package it uses

- The `Transport` contract: `audio_input`, `audio_output`, `stats`, `closed`, `aclose()`.
- `PcmAudioInput`, `PcmAudioOutput`, `PcmFormat`, `CallStats`.
- `CallRunner` from `livekit_any_sfu.runner`.
- Copy `transports/cloudflare/` (the SFU dials your server) or `transports/daily/` (your
  server joins a room). [CONTRIBUTING.md](../../CONTRIBUTING.md#adding-a-transport) has the
  steps.

## What "done" looks like

- The LiveKit agent starter runs on your SFU with only its last line changed.
- A browser (or the SFU's own demo client) talks to the agent, and the agent can be
  interrupted.
- Tests use a fake of your SFU, so they run without keys, like the others in `tests/`.
- Your README has a short recording and a latency number (voice to voice, p50).

## Stretch goals

- Two calls at once, each with its own job.
- Phone calls, if your SFU has SIP.
- Upstream it: open an issue with the "New transport" form and send a PR.
