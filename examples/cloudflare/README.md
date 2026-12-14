# Cloudflare Realtime SFU example

A browser voice call: your mic goes to Cloudflare Realtime SFU, and a LiveKit Agents voice
agent (OpenAI STT, LLM and TTS, Silero VAD) answers on its own track. All of the code is in
[`agent.py`](agent.py).

## Run

```sh
cp .env.example .env   # fill in CF_APP_ID, CF_APP_SECRET, OPENAI_API_KEY
uv run agent.py
```

Open the URL it prints and press **Start call**.

Cloudflare connects to your server over https. If `PUBLIC_URL` is empty and
[cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/)
is installed, the server opens a quick tunnel and prints its URL. Otherwise, set `PUBLIC_URL`
to an https URL that reaches port 8080.

The page shows live call stats: the browser's WebRTC numbers, the agent's per-turn latency,
and the audio from the SFU in each direction. The server logs the same stats when a call ends.
