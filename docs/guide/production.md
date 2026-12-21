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
- **One process per server.** To run several behind one address, set `BOX_URL` on each; see
  [below](#many-servers-behind-one-address).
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

## Many servers behind one address

Put a load balancer in front of the servers and set two addresses on each:

| Setting | |
| --- | --- |
| `PUBLIC_URL` | the load balancer, the same on every server. The phone webhook and the Twilio voice URL point here |
| `BOX_URL` | this server's own address, different on each. The load balancer sends `BOX_URL` paths to this server only |

The simplest `BOX_URL` is a path on the load balancer, such as `https://agent.example.com/box1`,
with the load balancer sending `/box1/...` to that server and stripping the prefix. Then no
server needs a public name of its own.

The load balancer sends everything else to any server whose `/readyz` answers 200. That
server owns the call, and the rest of the call comes back to it:

- **Browser calls.** `/api/call` answers with `box`, the server's `BOX_URL`. The page sends
  the answer, stats and hang-up there. A server that has just filled up can still get a call
  until the load balancer's next health check; it answers 503, and the page asks again. The
  playground does both; a page of your own should too.
- **Cloudflare WebSocket adapters** dial `BOX_URL`. In WebRTC mode the agent dials out and
  nothing comes back.
- **Cloudflare phone calls.** A full or draining server answers the webhook with 503.
  Cloudflare retries a 5xx up to three times in 20 seconds, and the load balancer sends the
  retry to a server with room. If no server took the call after 25 seconds, the caller hears
  busy (SIP 486). The call's later webhooks may reach another server, so the owner checks the
  call's state every 3 seconds to hear that it ended. A Twilio voice URL in front of
  Cloudflare SIP is answered by any server, full or not, since the webhook picks the server.
- **Daily phone calls.** Twilio's requests about a call (its transfer, an answered call the
  server placed) go to the owner's `BOX_URL`.

With `BOX_URL` unset, or equal to `PUBLIC_URL`, a server works alone exactly as before.

[`examples/many-servers`](https://github.com/shipvoicekit/livekit-any-sfu/tree/main/examples/many-servers)
has a working recipe: a Caddyfile for two servers and a systemd unit for each.

### Adding servers

Set `LOAD_THRESHOLD=0.7`, LiveKit's production default: above it a server's `/readyz` turns
503 and it takes no new calls. Add a server before they all get there, when the average
load across servers passes about 0.5. `/metrics` reports each server's load as
`anysfu_load` and its live calls as `anysfu_calls_active`, for your autoscaler or alerts.

Give each new server the next `BOX_URL`, and add it to the load balancer.

### Deploys

Replace one server at a time. A stop drains:

1. `/readyz` turns 503 at once, so the load balancer sends no new calls there.
2. Live calls finish, up to `DRAIN_TIMEOUT` (one hour by default).
3. The process exits, and its replacement starts.

Whatever stops the process (systemd, Docker, Kubernetes) must wait at least
`DRAIN_TIMEOUT` before it kills it: `TimeoutStopSec` in systemd, `stop_grace_period` in
Docker Compose, `terminationGracePeriodSeconds` in Kubernetes. Otherwise live calls are cut.

### Kubernetes

Every pod needs its own `BOX_URL`, because the rest of a call must reach the pod that took
it. That is true on both Cloudflare paths: browser follow-ups (answer, stats, hang-up) go to
`BOX_URL` in WebRTC mode too, and the WebSocket adapters dial it. Run the agent as a
StatefulSet, so pods have stable names (`agent-0`, `agent-1`), and route a path for each
(`/agent-0/...`) to its pod. Set `BOX_URL` from the pod name, for example
`https://agent.example.com/$(POD_NAME)`. Use `/readyz` as the readiness probe and
`/healthz` as the liveness probe.

### WebRTC mode

With `CF_TRANSPORT=webrtc` the agent is a WebRTC peer of Cloudflare: each server needs
outbound UDP to Cloudflare, and nothing has to dial in for the audio. Browser calls still
need the load balancer and `BOX_URL` for the call's other requests, and phone calls for the
webhook.

## Size

By CPU alone, a 2 vCPU server had room for roughly 17 Cloudflare calls at once with the
WebSocket adapters, or 13 with WebRTC, in our tests. Speech-to-text, the LLM and
text-to-speech run at your model providers, so measure with your own models; see
[Compare](compare.md).

## Logs

Each call's stats are logged as JSON when it ends. See [Call stats](call-stats.md).
