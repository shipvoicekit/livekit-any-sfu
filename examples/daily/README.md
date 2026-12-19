# Daily example

A browser voice call in a Daily room: you join from the browser, and a LiveKit Agents voice
agent (OpenAI STT, LLM and TTS, Silero VAD) answers as another participant. All of the code
is in [`agent.py`](agent.py), the same file as the Cloudflare example except for the import
and the last line.

## Run

```sh
cp .env.example .env   # fill in DAILY_API_KEY, OPENAI_API_KEY
uv run agent.py
```

It creates a private room, joins it as the agent and prints a link. Open the link in a
browser and start talking. The agent talks to one person at a time in that room; phone calls (see the main README) each get a room of their own.

No public URL is needed: the agent connects out to Daily. The room expires after two hours
(`DAILY_ROOM_TTL`), and the agent exits when it does. Ctrl-C deletes the room; pass
`--keep-room` to keep it, or set `DAILY_ROOM_URL` to use a room you already have.

The server logs each call's stats when it ends: the agent's per-turn latency and the audio
from Daily in each direction.
