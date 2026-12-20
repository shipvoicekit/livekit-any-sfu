# Introduction

livekit-any-sfu runs a voice agent built with [LiveKit Agents](https://github.com/livekit/agents)
on another media server (SFU). Your agent code stays the same: the same `AgentServer`,
`AgentSession`, plugins and tools. You change the last line of your agent file, and a small
**transport** carries the audio between that SFU and your agent.

```diff
-    cli.run_app(server)
+    cloudflare.run_app(server)   # or daily.run_app(server)
```

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/overview-dark.png">
  <img src="../assets/diagrams/overview.png" alt="A caller in a browser or on a phone reaches your SFU, Cloudflare or Daily. In one Python process, the livekit-any-sfu transport feeds AgentSession input and output to your unchanged LiveKit agent, which calls the STT, LLM and TTS APIs." width="1000">
</picture>

LiveKit Agents still runs your agent. Only the road the audio takes is different.

## When to use it

- Your app already runs on Cloudflare Realtime SFU or Daily, and you want a LiveKit agent
  in those calls.
- You want to answer a phone number through one of these SFUs with an agent you already
  wrote for LiveKit.
- You want to compare the same agent on different media servers.

## Install

You need Python 3.10 or newer.

```sh
pip install livekit-any-sfu                 # Cloudflare Realtime SFU
pip install "livekit-any-sfu[daily]"        # adds Daily (daily-python 0.40.0)
```

The package brings `livekit-agents` (`>=1.9.2,<1.10`). Add the LiveKit plugins your agent
uses as usual, for example `pip install livekit-plugins-openai livekit-plugins-silero`. With
uv, `uv add livekit-any-sfu` works the same way.

## Pick a guide

| You want | Read |
| --- | --- |
| Browser calls on Cloudflare Realtime SFU | [Browser calls on Cloudflare](cloudflare.md) |
| Browser calls in a Daily room | [Browser calls on Daily](daily.md) |
| A phone number through Cloudflare SIP dial-in (beta) | [Phone calls on Cloudflare](phone-cloudflare.md) |
| A phone number with transfer, keypad and calling out | [Phone calls on Daily](phone-daily.md) |
| To run it on a server | [Production](production.md) |
| Another SFU | [Write your own transport](custom-transport.md) |

To see what runs where first, read [Architecture](architecture.md). For what doesn't work
yet, read [Limits](limits.md).
