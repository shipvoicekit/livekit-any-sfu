# Compare

The same agent on different media servers: what each one does, what it costs, and how fast
it answered in our tests.

## Features

| | LiveKit Cloud | Cloudflare Realtime SFU | Daily |
| --- | --- | --- | --- |
| Agent code change | none (the starter) | one line: `cloudflare.run_app(server)` | one line: `daily.run_app(server)` |
| Browser calls | yes | yes | yes |
| Phone in | LiveKit SIP and Phone Numbers | Cloudflare SIP dial-in (beta) through `phone-setup` | your Twilio number through `phone-setup` (Daily SIP dial-in) |
| Keypad digits | yes | not yet | yes, both ways |
| Phone out, transfer | yes | not yet | yes, through your Twilio number |
| Public URL for the agent | no | yes with the adapters (a quick tunnel if `PUBLIC_URL` is unset); no with WebRTC | only for phone calls |

## Cloudflare and Daily in detail

| | Cloudflare Realtime SFU | Daily |
| --- | --- | --- |
| How the agent connects | Cloudflare dials your server's WebSocket adapters, or the agent is a WebRTC peer | the agent joins the room as a participant (daily-python) |
| Browser test page | served at `/` | Daily's own call page, through the printed link |
| Callers at once | one call per browser session, side by side | one person at a time in the browser room |
| Audio from the caller | 48 kHz stereo PCM (adapters) or Opus (WebRTC) | 16 kHz mono PCM |
| Phone providers | Twilio, Telnyx or any that can dial SIP over TLS | Twilio |
| Phone calls at once | side by side | side by side, one room each |

Both use the same commands (see [Commands](commands.md)) and log each call's
[stats](call-stats.md) when it ends.

## Price

| | LiveKit Cloud | Cloudflare Realtime SFU | Daily |
| --- | --- | --- | --- |
| Media price | $0.0005 per participant minute (Ship plan) | $0.05 per GB sent to clients | $0.00099 per participant minute, audio only |
| Free each month | 5,000 WebRTC minutes (Build plan) | 1,000 GB | 10,000 participant minutes |

Prices are from each vendor's pricing page in December 2026; check them before you plan
costs. Your agent runs on your own machine here, so agent hosting isn't part of these
numbers. Daily bills at the audio-only rate while nobody in the room sends video. For phone
calls, your provider bills its minutes, and Daily also bills SIP minutes (about $0.003 to
$0.02 a minute).

## Cloudflare: WebSocket adapters or WebRTC

The same agent ran on one server, and the same robot caller made the same calls through
each connection. The robot says five lines per call and times each reply.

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

Phone calls and video run only on the WebSocket adapters today. A phone call reaches the SFU
as an ordinary track, so the agent could pull it over WebRTC just as it does a browser
caller; the phone code still calls the adapters. The default stays `ws` until the WebRTC
path has more real calls behind it and handles phone calls.

## Phone latency

In earlier tests with OpenAI STT, LLM and TTS, callers heard the agent answer in about 3.1 s
on Cloudflare and about 2 to 2.5 s on Daily (p50). Most of that is the models. Put the agent
near the SFU's edge and the model APIs you use, and measure with [call stats](call-stats.md).

Comparing the same agent on several transports is one of the
[ideas to build](../ideas/three-transports.md).
