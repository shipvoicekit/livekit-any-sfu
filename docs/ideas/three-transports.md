# Same agent on three transports, latency compared

**Transport:** LiveKit, Cloudflare and Daily. **Difficulty:** Intermediate.

## The problem

Which media server gives the fastest voice agent from where you are? Run one agent file on all three and measure.

## Parts of the package it uses

`cli.run_app`, `cloudflare.run_app` and `daily.run_app` on the same `AgentServer`; the call stats each test page shows (voice to voice, end of turn, STT, LLM, TTS).

## What "done" looks like

A table of voice-to-voice p50 and p95 over at least 20 turns on each, with the same models, and a short write-up of what made the difference.

A full page with a diagram is on the way. Want to take this one now? Open an issue and say so.
