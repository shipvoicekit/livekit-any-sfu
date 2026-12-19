# Changelog

## Unreleased

- Phone calls on the Cloudflare transport through Cloudflare Realtime SFU SIP dial-in (beta).
  `python agent.py phone-setup` creates the SIP address and saves it to .env; `start` and
  `dev` then answer phone calls next to browser calls, with no change to `agent.py`. Each
  call runs the entrypoint once, with the caller as a SIP participant carrying
  `sip.phoneNumber` (and `sip.trunkPhoneNumber` through the Twilio voice URL route). The
  SIP webhook is checked by signature and pointed at the server's URL on every start.
  Caller audio is 8 kHz G.711, decoded with A-law or mu-law detection. Inbound only: no
  DTMF, transfer or dial-out.
- `CallRunner.run_call(..., caller=Caller(...))` sets who the job's remote participant is.

## 0.1.0 (unreleased)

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
