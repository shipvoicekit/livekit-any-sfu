# Changelog

## 0.5.1 (2026-12-24)

- livekit-any-sfu now lives in ShipVoice, as Any SFU: `pip install "shipvoice[anysfu]"`. This release only adds that notice.

## 0.5.0 (2026-12-21)

- Docs: a recipe for many servers behind Caddy (`examples/many-servers`), and in the
  Production guide when to add servers, deploys that do not cut calls, Kubernetes and WebRTC
  mode.

- Many servers behind one address. `PUBLIC_URL` is the load balancer and `BOX_URL` each
  server's own address (a path on the load balancer works). The server that takes a call
  owns it: browser calls get its `box` from `/api/call` (the playground asks again if a
  server that just filled up answers 503), Cloudflare's adapters dial it, and Twilio calls
  back to it about Daily phone calls. Any server answers the Twilio voice URL in front of
  Cloudflare SIP, since the SIP webhook that follows picks the server. A full or draining server answers the
  Cloudflare SIP webhook with 503, so Cloudflare's retry reaches a server with room; if none
  takes the call, the caller hears busy. Unset, a single server works as before.

- Calls per server, health and drain, as LiveKit's agent servers do. `MAX_CALLS` and
  `LOAD_THRESHOLD` (or the `AgentServer`'s own `load_threshold` and `load_fnc`) cap the
  calls one server takes; a full server answers new browser calls and Twilio voice URLs with
  503 and rejects Cloudflare SIP calls, so they can go elsewhere (with many servers, see
  above: any server answers the Twilio voice URL in front of Cloudflare SIP). `/healthz`, `/readyz` and
  `/metrics` (Prometheus) report its state. SIGTERM or Ctrl-C drains: no new calls, live
  ones finish, up to `DRAIN_TIMEOUT` (the `AgentServer`'s `drain_timeout`, one hour); a
  second signal stops at once. Unset, a single server only changes in one way: it now
  drains on stop.

- Cloudflare: phone calls in WebRTC mode (`CF_TRANSPORT=webrtc`). The agent's own peer
  publishes its voice and pulls the SIP caller's track like a browser mic; aiortc decodes
  whatever codec Cloudflare offers for it (G.711 or Opus) and the audio is resampled to the
  agent's wire format in one place, `webrtc.WireResampler`. The webhook still needs a
  public URL.

- Cloudflare: an optional WebRTC connection for the agent. With `CF_TRANSPORT=webrtc` and the
  `webrtc` extra, the agent joins Cloudflare Realtime SFU as a WebRTC peer itself (aiortc),
  with no WebSocket adapters and no public URL for browser calls. The WebSocket adapters
  remain the default; video is not built for WebRTC mode yet. A new docs page compares the
  two with measurements.
- Docs at [anysfu.shipvoice.dev](https://anysfu.shipvoice.dev): a guide in `docs/guide`
  (get started, transports, phone calls, guides, reference) with a generated API reference,
  plus Builds and ideas to build. The README is shorter and links to it, and the project has
  a logo.
- Docs restructured into Start here (introduction, architecture, limits), Guides (browser
  and phone calls on Cloudflare and on Daily, production, your own transport), Compare and
  Reference (commands, environment, phone controls, call stats, API), with hand-drawn
  diagrams. Old page URLs redirect to their new homes.

## 0.4.0 (2026-12-19)

- Daily phone calls: transfer, hang-up, keypad digits out and calling out, with LiveKit's own
  agent code. On a phone call the job's `transfer_sip_participant`, `add_sip_participant`,
  `delete_room`, `ctx.api.sip` / `ctx.api.room` and `local_participant.publish_dtmf` now act
  on the call instead of doing nothing (as they do in a fake job).
  - Transfer: Daily sends a SIP REFER to Twilio; the `<Dial>` we answer with carries a
    `referUrl`, and Twilio dials the target (`+1...`, `tel:` or `sip:`) and Daily leaves. If
    the REFER can't be sent, Twilio's REST API moves the call. If the target doesn't pick up,
    the caller hears "Sorry, they didn't answer" before the call ends.
  - Hang-up (`ctx.delete_room()`, `EndCallTool`): the agent leaves, the room is deleted and,
    with Twilio credentials, the Twilio call is completed.
  - Digits out: Daily `send_dtmf` on the caller's session.
  - Calling out: `python agent.py dial +1...` (or `POST /daily/twilio/dial/<token>`) prepares
    a room, then rings the number from `TWILIO_PHONE_NUMBER` through Twilio's REST API. The job
    starts when they answer, with `ctx.job.metadata` `{"phone_number": ...}`, and
    `create_sip_participant` for that number returns the answered call.
  - `DAILY_PHONE_ALLOW` limits the numbers called and transferred to; `DAILY_PHONE_MAX_CALL_S`
    caps a call.
  - New example: `examples/daily/phone_agent.py`.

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
