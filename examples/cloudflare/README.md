# Example: browser call on Cloudflare Realtime SFU

A browser publishes its mic to Cloudflare Realtime SFU (Serverless SFU). A LiveKit Agents
`AgentSession` hears it through `livekit-any-sfu`'s Cloudflare connector and answers on a
new SFU track. No LiveKit server is involved. The page shows live latency and audio stats.

```
browser mic ──WebRTC──> Cloudflare SFU ──egress adapter (wss, PCM)──> this server ─> AgentSession
browser     <──WebRTC── Cloudflare SFU <──ingest adapter (wss, PCM)── this server <─ AgentSession
```

| File | What it is |
| --- | --- |
| `agent.py` | the agent: OpenAI STT, LLM and TTS plus Silero VAD; swap in any LiveKit Agents plugin |
| `server.py` | aiohttp app: page, Cloudflare session/track API calls, adapter sockets, `run_agent` |
| `index.html` | test page: publish mic, play the agent, show stats |

## Run

You need [uv](https://docs.astral.sh/uv/), a Cloudflare Realtime SFU app
(Cloudflare dashboard > Realtime > Serverless SFU > Create), an OpenAI key, and
[cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/)
so Cloudflare can reach your machine.

```sh
cd examples/cloudflare
cloudflared tunnel --url http://localhost:8080    # note the https://....trycloudflare.com URL
cp .env.example .env                               # fill in the values; PUBLIC_URL = that URL
set -a; source .env; set +a
uv run server.py
```

Open `PUBLIC_URL` in Chrome (the mic needs https), press **Start call**, and talk.

## How a call is set up

1. The page publishes the mic to the SFU as track `mic` (`POST /api/publish`).
2. `POST /api/call` runs `CloudflareAdapters.connect(session, "mic")`: an ingest adapter
   for the agent's voice and an egress adapter for the caller's mic, both dialing this
   server. Then it pulls `transport.agent_track` into the browser's session.
3. The page answers the SFU's offer (`POST /api/answer`) and `run_agent` starts the session.
4. `GET /api/stats?callId=...` returns the call's stats while it runs; the server logs them
   when the call ends.
