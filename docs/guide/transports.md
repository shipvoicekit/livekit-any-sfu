# Transports

A transport connects one SFU to your agent. For each call it gives the agent session an audio
input (the caller) and an audio output (the agent's voice), and it ends the job when the call
ends. Everything above it, your `AgentServer`, entrypoint, plugins and tools, stays as you
wrote it for LiveKit.

| SFU | Status | Install | Page |
| --- | --- | --- | --- |
| Cloudflare Realtime SFU | available | `pip install livekit-any-sfu` | [Cloudflare](cloudflare.md) |
| Daily | available | `pip install "livekit-any-sfu[daily]"` | [Daily](daily.md) |
| WHIP / WHEP, mediasoup, Janus, Vonage Video | planned | | [Write your own](custom-transport.md) |

## How they differ

| | Cloudflare Realtime SFU | Daily |
| --- | --- | --- |
| How the agent connects | Cloudflare dials your server's WebSocket adapters | the agent joins the room as a participant (daily-python) |
| Public URL for browser calls | yes: `PUBLIC_URL` or a cloudflared quick tunnel | no |
| Browser test page | served at `/` | Daily's own call page, through the printed link |
| Callers at once | one call per browser session, side by side | one person at a time in the browser room |
| Audio from the caller | 48 kHz stereo PCM | 16 kHz mono PCM |
| Phone calls | Cloudflare SIP dial-in (beta), inbound only | your Twilio number through Daily SIP dial-in |
| Transfer, keypad, calling out | not yet | yes |

Both use the same commands: `start` or `dev` to serve, `phone-setup` for phone calls. Both
log each call's [stats](call-stats.md) when it ends.

## Choosing

- Already on one of these SFUs? Use that transport; your users' clients don't change.
- Need transfers, keypad digits or outbound calls today? Daily has them.
- See [Where the media runs](media.md) for a side-by-side with LiveKit Cloud, including
  prices.
