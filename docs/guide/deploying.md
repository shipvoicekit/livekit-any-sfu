# Deploying

`python agent.py start` is the whole server: it runs your `AgentServer` and every call in
that one process. Run it like any long-lived Python service, under systemd, a container or
a process manager, with the environment variables from the
[reference](environment.md).

## Checklist

- **Secrets in the environment**, not in the repo. `phone-setup` writes to `.env` in the
  working directory; keep that file out of git, or copy its values into your secret store.
- **A stable `PUBLIC_URL`** when something has to reach the server: Cloudflare browser and
  phone calls, and Daily phone calls. A quick tunnel is fine for trying it out, but its URL
  changes on every start, and a Twilio voice URL would break.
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

The server listens on `PORT` (default 8080). Daily browser calls need no open port; the
agent connects out to Daily.

## Logs

Each call's stats are logged when it ends. See [Call stats](call-stats.md).
