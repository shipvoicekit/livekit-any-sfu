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
- **Stop with SIGTERM or Ctrl-C.** The server drains first: it takes no new calls and waits
  for live ones to end (see below). Then rooms the server created are deleted and the agent
  server stops. A second signal stops it at once.

## Ports

The server listens on `PORT` (default 8080); put TLS on 443 in front of it, with a proxy or
a tunnel. Daily browser calls and Cloudflare browser calls in WebRTC mode need no open
port: the agent connects out. Phone calls on Cloudflare need a public URL in both modes, for
the webhook that announces each call.

## Calls per server, health and drain

LiveKit's own agent servers refuse jobs above a load threshold and finish running jobs
before they stop. This server does the same with the same knobs, so a load balancer or an
orchestrator can treat it like any other service:

| Setting | |
| --- | --- |
| `MAX_CALLS` | the most calls at once; unset is no limit |
| `LOAD_THRESHOLD` | refuse new calls while the `AgentServer`'s `load_fnc` (CPU by default) is above this; unset is off, or the `load_threshold` you set on the `AgentServer`. LiveKit's production default is 0.7 |
| `DRAIN_TIMEOUT` | seconds a stopping server waits for live calls; default the `AgentServer`'s `drain_timeout`, one hour |

Unset, nothing changes for a single server except that it drains when stopped.

A full or draining server turns new calls away so they can go elsewhere:

- a browser call (Cloudflare `/api/call`) gets HTTP 503 with `Retry-After`;
- a Twilio voice URL (Cloudflare or Daily) gets 503, and Twilio tries the number's fallback
  URL if you set one;
- a Cloudflare SIP call is rejected with SIP 503;
- a person joining the Daily room is left without an agent.

Three routes report the server's state, on the same port:

| Route | |
| --- | --- |
| `/healthz` | 200 while the process serves, draining included |
| `/readyz` | 200 while it takes calls; 503 when full or draining, with the reason |
| `/metrics` | Prometheus text: live calls, calls started and refused (by reason), load, draining |

A Daily server without phone calls has no HTTP port; set `HEALTH_PORT` to serve these routes.

Give a container orchestrator a stop grace period as long as `DRAIN_TIMEOUT`, or live calls
end when it kills the process.

## Size

By CPU alone, a 2 vCPU server had room for roughly 17 Cloudflare calls at once with the
WebSocket adapters, or 13 with WebRTC, in our tests. Speech-to-text, the LLM and
text-to-speech run at your model providers, so measure with your own models; see
[Compare](compare.md).

## Logs

Each call's stats are logged as JSON when it ends. See [Call stats](call-stats.md).
