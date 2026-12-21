# Production

`python agent.py start` is the whole server: it runs your `AgentServer` and every call in
that one process. Run it like any long-lived Python service, under systemd, a container or
a process manager, with the environment variables from the [reference](environment.md).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/guide-production-dark.png">
  <img src="../assets/diagrams/guide-production.png" alt="One server process on PORT 8080 behind TLS on 443, with secrets in the environment, a stable PUBLIC_URL, WebSocket upgrades on /cf-adapter/, and outbound-only connections for Daily browser calls and Cloudflare WebRTC." width="1000">
</picture>

## Checklist

- **Secrets in the environment**, not in the repo. `phone-setup` writes to `.env` in the
  working directory; keep that file out of git, or copy its values into your secret store.
- **A stable `PUBLIC_URL`** when something has to reach the server: Cloudflare browser calls
  with the WebSocket adapters, Cloudflare phone calls, and Daily phone calls. A quick tunnel
  is fine for trying it out, but its URL changes on every start, and a Twilio voice URL
  would break.
- **WebSocket upgrades** on `/cf-adapter/` if a proxy or load balancer sits in front of a
  Cloudflare server.
- **One process per server.** Calls are not dispatched across machines. To run several
  servers, give each its own SFU app or phone number.
- **Room lifetime** on Daily: a created room lives `DAILY_ROOM_TTL` seconds (default 7200),
  then the program exits. Set `DAILY_ROOM_URL` to a room you manage, or restart the process
  when it exits.
- **Shut down with SIGTERM or Ctrl-C.** Calls end, rooms the server created are deleted and
  the agent server stops.

## Ports

The server listens on `PORT` (default 8080); put TLS on 443 in front of it, with a proxy or
a tunnel. Daily browser calls and Cloudflare browser calls in WebRTC mode need no open
port: the agent connects out. Phone calls on Cloudflare need a public URL in both modes, for
the webhook that announces each call.

## Size

By CPU alone, a 2 vCPU server had room for roughly 17 Cloudflare calls at once with the
WebSocket adapters, or 13 with WebRTC, in our tests. Speech-to-text, the LLM and
text-to-speech run at your model providers, so measure with your own models; see
[Compare](compare.md).

## Logs

Each call's stats are logged as JSON when it ends. See [Call stats](call-stats.md).
