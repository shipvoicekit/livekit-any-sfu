# Daily

The Daily transport runs your agent in a [Daily](https://www.daily.co/) room. The agent
joins as a participant through daily-python, a full WebRTC client in your process, so there
is nothing to host and no public URL for browser calls.

```sh
pip install "livekit-any-sfu[daily]"
```

```python
from livekit_any_sfu.transports import daily

if __name__ == "__main__":
    daily.run_app(server)  # in place of cli.run_app(server)
```

## Set up

1. In the Daily dashboard, open **Developers** and copy your API key.
2. Set `DAILY_API_KEY`.
3. Run `python agent.py` and open the link it prints.

## How a call runs

`run_app` creates a private room, joins it as the agent with an audio-only client, and prints
a link with a guest token. Each person who joins runs your entrypoint once, with them as the
job's remote participant. The agent talks to one person at a time in that room.

The caller's microphone arrives as 16 kHz mono PCM every 20 ms. The agent's voice goes out
as its microphone track at 24 kHz mono, so every Daily client plays it like any other mic.

When the room expires, Daily removes the agent and the program exits. Ctrl-C ends the
calls, leaves, and deletes the room it created.

## Options

| Argument | Environment | Default | |
| --- | --- | --- | --- |
| `api_key` | `DAILY_API_KEY` | | required |
| `room_url` | `DAILY_ROOM_URL` | create one | use this room; it is never deleted |
| `room_ttl_s` | `DAILY_ROOM_TTL` | `7200` | lifetime of a created room, in seconds |
| `keep_room` | `--keep-room` flag | `False` | keep a created room on exit |
| `public_url` | `PUBLIC_URL` | quick tunnel | phone calls only |
| `port` | `PORT` | `8080` | phone calls only |

## Commands

| Command | |
| --- | --- |
| `python agent.py` or `start` or `dev` | serve the browser room, and phone calls once set up |
| `python agent.py phone-setup` | save `DAILY_PHONE_TOKEN` to .env and print the Twilio voice URL |
| `python agent.py dial +15551234567` | ask the running agent to call a number |

## Lower-level pieces

`serve_room`, `DailyBot` and `DailyTransport` let you run the room yourself. See the
[API reference](https://anysfu.shipvoice.dev/docs/api/daily/).

## Phone calls

Each phone call gets a Daily room of its own, with transfer, keypad and calling out. See
[Daily and Twilio](phone-daily.md).
