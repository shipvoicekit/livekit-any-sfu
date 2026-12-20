# Introduction

livekit-any-sfu runs a voice agent built with [LiveKit Agents](https://github.com/livekit/agents)
on another media server (SFU). Your agent code stays the same: the same `AgentServer`,
`AgentSession`, plugins and tools. You change the last line of your agent file, and a small
**transport** carries the audio between that SFU and your agent.

```diff
-    cli.run_app(server)
+    daily.run_app(server)        # or cloudflare.run_app(server)
```

## How it works

![What's inside livekit-any-sfu: transports, audio I/O, call runner and stats between the SFU and your agent](../assets/components.png)

- **Transports** talk to one SFU each. Today: Cloudflare Realtime SFU and Daily.
- **Audio I/O** turns the SFU's PCM into the audio input and output an `AgentSession` reads
  and writes, the way LiveKit's own room I/O does.
- **Call runner** starts your `AgentServer` in this process and runs your entrypoint once per
  call, with the caller as the job's remote participant.
- **Stats** record how the audio arrived and left, next to LiveKit Agents' own per-turn
  latency.

LiveKit Agents still runs your agent. Only the road the audio takes is different.

## When to use it

- Your app already runs on Cloudflare Realtime SFU or Daily, and you want a LiveKit agent
  in those calls.
- You want to answer a phone number through one of these SFUs with an agent you already
  wrote for LiveKit.
- You want to compare the same agent on different media servers.

## Good to know

- Calls run in the process you start. There's no dispatch across machines.
- Room features such as noise cancellation, data streams and RPC are ignored on a call.
- It relies on LiveKit Agents internals, so it pins `livekit-agents>=1.9.2,<1.10`.

Next: [Install](install.md).
