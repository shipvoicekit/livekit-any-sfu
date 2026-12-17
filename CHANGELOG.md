# Changelog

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
