# Environment variables

Every setting can come from the environment. Arguments to `run_app` take precedence.

## Shared

| Variable | Used by | |
| --- | --- | --- |
| `PUBLIC_URL` | Cloudflare; Daily phone calls | https URL that reaches this server; unset starts a cloudflared quick tunnel |
| `PORT` | both | port to listen on (default 8080) |
| `BOX_URL` | both | with many servers behind `PUBLIC_URL`: this server's own address (default `PUBLIC_URL`) |
| `MAX_CALLS` | both | the most calls at once (default: no limit) |
| `LOAD_THRESHOLD` | both | refuse new calls above this `load_fnc` value (default: off) |
| `DRAIN_TIMEOUT` | both | seconds a stopping server waits for live calls (default 3600) |
| `HEALTH_PORT` | Daily | without phone calls: serve `/healthz`, `/readyz` and `/metrics` on this port |

## Cloudflare Realtime SFU

| Variable | |
| --- | --- |
| `CF_APP_ID`, `CF_APP_SECRET` | the Serverless SFU app (required) |
| `CF_TRANSPORT` | `ws` (default): Cloudflare's WebSocket adapters; `webrtc`: the agent is a WebRTC peer of the SFU (experimental, needs the `webrtc` extra) |
| `CF_SIP_CONFIG_ID` | phone: the SIP dial-in address; written by `phone-setup` |
| `CF_SIP_SIGNING_SECRET` | phone: checks Cloudflare's webhooks; written by `phone-setup` |
| `CF_SIP_URI`, `CF_SIP_USERNAME`, `CF_SIP_PASSWORD` | phone: where and how the provider sends calls; written by `phone-setup` |
| `CF_SIP_TWIML_TOKEN` | phone: part of the Twilio voice URL; written by `phone-setup` |
| `CF_SIP_G711_LAW` | phone: `auto` (default), `alaw` or `ulaw` |

Phone calls are on when `CF_SIP_CONFIG_ID` and `CF_SIP_SIGNING_SECRET` are both set.

## Daily

| Variable | |
| --- | --- |
| `DAILY_API_KEY` | Daily API key (required) |
| `DAILY_ROOM_URL` | use this room instead of creating one; it is never deleted |
| `DAILY_ROOM_TTL` | lifetime of a created room, in seconds (default 7200) |
| `DAILY_PHONE_TOKEN` | turns phone calls on; part of the Twilio voice URL; written by `phone-setup` |
| `TWILIO_AUTH_TOKEN` | checks Twilio's request signature; with the account SID, places and moves calls |
| `TWILIO_ACCOUNT_SID` | calling out, and moving a call when a transfer can't go by SIP REFER |
| `TWILIO_API_KEY`, `TWILIO_API_SECRET` | instead of the auth token, for the REST API |
| `TWILIO_PHONE_NUMBER` | the number calls go out from |
| `DAILY_PHONE_ALLOW` | number prefixes calls and transfers may go to, for example `+1,+44`; unset allows any |
| `DAILY_PHONE_MAX_CALL_S` | the longest phone call, in seconds (default 3600) |

Your agent's own keys, such as `OPENAI_API_KEY`, are read by the LiveKit plugins as usual.
