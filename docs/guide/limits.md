# Limits

What doesn't work yet, so you find out here and not in a call.

## Everywhere

- **One process.** Calls run in the process you start. There's no dispatch across machines;
  to run several servers, give each its own SFU app or phone number.
- **No LiveKit room.** Room features such as noise cancellation, data streams and RPC are
  ignored on a call.
- **Pinned to LiveKit Agents 1.9.** It relies on LiveKit Agents internals, so it pins
  `livekit-agents>=1.9.2,<1.10`.

## Cloudflare

- **A public URL** for browser and phone calls in the default mode: Cloudflare dials your
  server. WebRTC mode needs one only for phone calls, for the webhook that announces each
  call.
- **WebRTC mode is experimental.** It needs Python 3.12 or newer and doesn't take video
  yet.
- **The test page** at `/` is for trying it out. Your own app publishes the browser's mic
  through the same HTTP API; see [Cloudflare](cloudflare.md#your-own-server).

## Cloudflare phone calls

Cloudflare SIP dial-in is in beta:

- Inbound calls only: no keypad digits, no transfer, no calling out. On these calls the
  [phone controls](phone-controls.md) do nothing, as in a LiveKit test job.
- Caller audio is 8 kHz G.711. The transport detects A-law or mu-law; set `CF_SIP_G711_LAW`
  to `alaw` or `ulaw` to fix it.
- An update on Cloudflare's side can drop a live call.

## Daily

- **One person at a time** in the browser room the agent creates. Phone calls each get a
  room of their own, so they run side by side.
- **Rooms expire.** A created room lives `DAILY_ROOM_TTL` seconds (default 7200); then Daily
  removes the agent and the program exits. Set `DAILY_ROOM_URL` to use a room you manage.
- **Twilio only** for phone calls today.

## Other SFUs

WHIP / WHEP, mediasoup, Janus and Vonage Video are planned. Until then you can
[write your own transport](custom-transport.md).
