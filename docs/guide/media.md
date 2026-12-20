# Where the media runs

The same agent, on three media servers:

| | LiveKit Cloud | Cloudflare Realtime SFU | Daily |
| --- | --- | --- | --- |
| Agent code change | none (the starter) | one line: `cloudflare.run_app(server)` | one line: `daily.run_app(server)` |
| Browser calls | yes | yes | yes |
| Phone in | LiveKit SIP and Phone Numbers | Cloudflare SIP dial-in (beta) through `phone-setup` | your Twilio number through `phone-setup` (Daily SIP dial-in) |
| Keypad digits | yes | not yet | yes, both ways |
| Phone out, transfer | yes | not yet | yes, through your Twilio number |
| Public URL for the agent | no | yes (a quick tunnel if `PUBLIC_URL` is unset) | only for phone calls |
| Media price | $0.0005 per participant minute (Ship plan) | $0.05 per GB sent to clients | $0.00099 per participant minute, audio only |
| Free each month | 5,000 WebRTC minutes (Build plan) | 1,000 GB | 10,000 participant minutes |

Prices are from each vendor's pricing page in December 2026; check them before you plan
costs. Your agent runs on your own machine here, so agent hosting isn't part of these
numbers. Daily bills at the audio-only rate while nobody in the room sends video.

## Latency

In our tests with OpenAI STT, LLM and TTS, the agent answered in about 1.9 s on Cloudflare
browser calls, 3.1 s on Cloudflare phone calls and 2 to 2.5 s on Daily phone calls (p50).
Most of that is the models. Put the agent near the SFU's edge and the model APIs you use,
and measure with [call stats](call-stats.md).

Comparing the same agent on several transports is one of the
[ideas to build](../ideas/three-transports.md).
