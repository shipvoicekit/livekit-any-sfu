# Quickstart

Take the [LiveKit agent starter](https://github.com/livekit-examples/agent-starter-python/blob/main/src/agent.py),
or any agent built with `AgentServer`, and change its last line. Pick your SFU:

<!-- tabs -->

### Cloudflare

```diff
+from livekit_any_sfu.transports import cloudflare
 ...
 if __name__ == "__main__":
-    cli.run_app(server)
+    cloudflare.run_app(server)
```

```sh
pip install livekit-any-sfu livekit-plugins-openai livekit-plugins-silero python-dotenv
curl -O https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/examples/cloudflare/agent.py
export CF_APP_ID=... CF_APP_SECRET=... OPENAI_API_KEY=...
python agent.py
```

Open the URL it prints and press **Start call**. Cloudflare connects to your machine over
https: set `PUBLIC_URL`, or install cloudflared and a quick tunnel starts for you.

### Daily

```diff
+from livekit_any_sfu.transports import daily
 ...
 if __name__ == "__main__":
-    cli.run_app(server)
+    daily.run_app(server)
```

```sh
pip install "livekit-any-sfu[daily]" livekit-plugins-openai livekit-plugins-silero python-dotenv
curl -O https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/examples/daily/agent.py
export DAILY_API_KEY=... OPENAI_API_KEY=...
python agent.py
```

It creates a private Daily room, joins it as the agent and prints a link. Open the link and
start talking. The room is deleted when you stop the agent. Your agent connects out to Daily,
so there is nothing to expose.

<!-- /tabs -->

## What just happened

`run_app` started your `AgentServer` in this process. When someone joined, it ran your
entrypoint once, as a LiveKit job, and pointed the session's audio at the SFU. Inside the job,
`session.start(agent=..., room=ctx.room)` works as before.

## Commands

The same file takes these commands, on both transports:

| Command | What it does |
| --- | --- |
| `python agent.py` or `start` or `dev` | serve calls |
| `python agent.py phone-setup` | set up phone calls (see [Phone calls](phone-calls.md)) |
| `python agent.py --help` | list the commands and environment variables |

Daily also has `dial +15551234567` and `--keep-room`. See [Daily](daily.md).
