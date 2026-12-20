# Cloudflare: WebSocket adapters or WebRTC

The Cloudflare transport can connect your agent to Cloudflare Realtime SFU in two ways. This
page says what each one does, what we measured, and which one to use.

| | WebSocket adapters (`CF_TRANSPORT=ws`, the default) | WebRTC (`CF_TRANSPORT=webrtc`, experimental) |
| --- | --- | --- |
| How the agent connects | Cloudflare dials your server's WebSocket endpoints | the agent dials Cloudflare as a WebRTC peer (aiortc) |
| What travels to the agent | 48 kHz stereo PCM over TCP, JPEG video at about 1 fps | Opus over UDP |
| Public URL needed | yes (`PUBLIC_URL` or a tunnel) | no |
| Phone calls | yes | not built yet |
| Video | about 1 JPEG a second, decoded by Cloudflare | not built yet |
| Extra install | none | `pip install "livekit-any-sfu[webrtc]"` (Python 3.12 or newer) |

## Why there are two

Cloudflare offers WebSocket adapters for exactly this job: server-side audio processing,
speech-to-text and text-to-speech. With them the agent never runs WebRTC. Cloudflare
decodes Opus, hands over plain PCM, and reconnects for up to 5 seconds if the connection
drops. The costs: Cloudflare has to reach your server, raw PCM is about 1.5 Mbit/s in each
direction, and TCP holds up the audio behind any lost packet.

As a WebRTC peer, the agent gets the same audio as Opus over UDP and needs no public URL.
The cost is on the agent's side: aiortc runs the WebRTC stack in Python, with C libraries
for Opus and encryption.

Neither choice is obviously better on paper, so we measured both.

## What we measured

The same agent ran on one server, and the same robot caller made the same calls through
each transport. The robot says five lines per call and times each reply.

- Server: AWS c7i.large (2 vCPU) in ca-central-1, December 20, 2026
- Models: LiveKit Inference with `deepgram/nova-3`, `openai/gpt-4.1-mini` and `cartesia/sonic-3`, the same for every transport
- Calls: 20 per transport, 100 lines each
- Caller: a laptop in Toronto
- Bench and raw data: [anysfu-transports-compared](https://github.com/mahimairaja/anysfu-transports-compared)

| | WebSocket adapters | WebRTC | LiveKit Cloud, for reference |
| --- | --- | --- | --- |
| Reply heard, p50 | 1.44 s | 1.22 s | 0.80 s |
| Reply heard, p95 | 1.96 s | 1.77 s | 1.36 s |
| Lines answered | 100 of 100 | 100 of 100 | 100 of 100 |
| Lost packets | 0 | 0 | not reported |
| Late agent frames | 0 | 3 | not reported |
| Agent CPU, seconds per call minute | 6.8 | 9.3 | 11.7 |
| Agent memory, idle / peak | 630 / 970 MB | 630 / 1,010 MB | 1,790 / 2,920 MB |

"Reply heard" runs from the end of the robot's line to the first agent audio the robot hears.

What the numbers say:

- WebRTC replies arrive about 0.2 s sooner than WebSocket ones: 218 ms at the median, with a
  95% bootstrap interval of 42 to 390 ms. That is the PCM-over-TCP path and the adapter hop
  showing up.
- WebRTC costs about 37% more agent CPU (9.3 against 6.8 seconds per call minute). That is
  aiortc. By CPU alone, a 2 vCPU server has room for roughly 17 WebSocket calls or 13 WebRTC
  calls at once.
- Neither dropped anything that matters. Every line was answered, and neither transport lost
  a packet.
- LiveKit Cloud answered another 0.4 s sooner. Part of that gap is the robot itself: it
  listens through Chrome for Cloudflare and through the LiveKit Python SDK for LiveKit, and
  Chrome adds its own jitter buffer. The two Cloudflare columns share the same robot, so
  they compare fairly with each other.
- LiveKit's memory is higher because its agent server keeps idle job processes ready, each
  with the models loaded. The Cloudflare transport runs calls side by side in one process.

## Which to use

- **Browser calls on Cloudflare: use WebRTC.** It answers sooner, needs no public URL, and
  moves about 1/40th of the audio bandwidth. The extra CPU is small next to speech-to-text,
  the LLM and text-to-speech.
- **Phone calls, or the tightest CPU budget: use the WebSocket adapters.** They use the least
  CPU per call, and phone calls run only on them today.
- **Video:** use the WebSocket adapters. Cloudflare decodes the camera and sends about one
  JPEG a second, which is all a vision model needs.

These limits are in this code, not in WebRTC. A phone call reaches the SFU as an ordinary
track, so the agent could pull it over WebRTC just as it does a browser caller; the phone
code still calls the adapters. The agent could also pull the video track over WebRTC, but
then it would decode every frame itself in Python, only to keep about one a second.

The default stays `ws` until the WebRTC path has more real calls behind it and handles
phone calls.

## Switch

```bash
pip install "livekit-any-sfu[cloudflare,webrtc]"
CF_TRANSPORT=webrtc python agent.py
```

Nothing else in your agent changes.
