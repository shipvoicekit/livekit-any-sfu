# Changelog

## 0.3.0 (2026-12-19)

- Phone calls on the Daily transport. `python agent.py phone-setup` saves a
  `DAILY_PHONE_TOKEN`; with it set, `start` and `dev` also answer a Twilio number whose voice
  URL is `<PUBLIC_URL>/daily/twilio/voice/<token>`. Each call gets a new private Daily room
  with SIP dial-in on Daily's own SIP provider: the agent joins, waits for `dialin-ready`,
  and Twilio's call is sent to the room's SIP address with `<Dial><Sip>`. The caller is a SIP
  participant with `sip.phoneNumber` and `sip.trunkPhoneNumber`. Calls run side by side and
  each room is deleted when its call ends. With `TWILIO_AUTH_TOKEN` set, Twilio's request
  signature is checked. Buys nothing and changes nothing at Twilio.
- Keypad digits: `CallRunner.send_dtmf(name, digit)` makes the job's room emit
  `sip_dtmf_received` with an `rtc.SipDTMF`, as LiveKit SIP does. Daily phone calls use it.
- Fix: calls running at the same time shared one stand-in room, so the last caller's
  identity and attributes showed in every job. Each job now gets its own room, with working
  room events.

## 0.2.0 (2026-12-19)

- Daily transport: `livekit_any_sfu.transports.daily.run_app(server)` serves an unchanged
  `AgentServer` in a Daily room. It creates a private room (or uses `DAILY_ROOM_URL`),
  joins it as the agent with an audio-only, camera-off client, and prints a link to join.
  Each person who joins runs the entrypoint once, with them as the job's remote
  participant. One person at a time. When the room expires the program exits; Ctrl-C and
  expiry both leave, release the client, delete a room it created, then shut Daily down.
  Install with `pip install "livekit-any-sfu[daily]"` (pins `daily-python==0.40.0`).
- Phone calls on the Cloudflare transport through Cloudflare Realtime SFU SIP dial-in (beta).
  `python agent.py phone-setup` creates the SIP address and saves it to .env; `start` and
  `dev` then answer phone calls next to browser calls, with no change to `agent.py`. Each
  call runs the entrypoint once, with the caller as a SIP participant carrying
  `sip.phoneNumber` (and `sip.trunkPhoneNumber` through the Twilio voice URL route). The
  SIP webhook is checked by signature and pointed at the server's URL on every start.
  Caller audio is 8 kHz G.711, decoded with A-law or mu-law detection. Inbound only: no
  DTMF, transfer or dial-out.
- `CallRunner.run_call(..., caller=Caller(...))` sets who the job's remote participant is.

## 0.1.0 (2026-12-18)

First release.

- `livekit_any_sfu.transports.cloudflare.run_app(server)` serves an unchanged LiveKit
  `AgentServer` on Cloudflare Realtime SFU: replace `cli.run_app(server)` and nothing else.
- Each call runs your entrypoint as a LiveKit job; calls run side by side, one job thread each.
- Bundled test page with live call stats, and a cloudflared quick tunnel when `PUBLIC_URL`
  is unset.
- SFU-agnostic core (`PcmAudioInput`, `PcmAudioOutput`, `CallRunner`, `serve`, `CallStats`)
  for adding transports.
- Requires `livekit-agents>=1.9.2,<1.10`. `tests/test_livekit_internals.py` guards the
  internals the runner relies on, and CI runs it on 1.9.2 and on the newest 1.9.x.
