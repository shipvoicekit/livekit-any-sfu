# Browser calls on Daily

Run your agent in a [Daily](https://www.daily.co/) room and talk to it from a browser. The
agent joins as a participant through daily-python, so there is nothing to host and no public
URL for browser calls.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/guide-daily-dark.png">
  <img src="../assets/diagrams/guide-daily.png" alt="Steps of a Daily call: start the agent, it creates a private room and tokens, joins with daily-python, prints a link with a guest token, and the person who opens it gets the agent." width="1000">
</picture>

## 1. Change one line

```diff
+from livekit_any_sfu.transports import daily
 ...
 if __name__ == "__main__":
-    cli.run_app(server)
+    daily.run_app(server)
```

## 2. Get an API key

In the Daily dashboard, open **Developers** and copy your API key. Put it in `.env`:

```sh
DAILY_API_KEY=...
OPENAI_API_KEY=...
```

## 3. Run it

```sh
pip install "livekit-any-sfu[daily]" livekit-plugins-openai livekit-plugins-silero python-dotenv
curl -O https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/examples/daily/agent.py
python agent.py
```

It creates a private room, joins it as the agent and prints a link with a guest token. Open
the link and start talking. Each person who joins runs your entrypoint once, with them as the
job's remote participant; the agent talks to one person at a time in that room.

When the room expires, Daily removes the agent and the program exits. Ctrl-C ends the calls,
leaves, and deletes the room it created.

## Options

| Argument | Environment | Default | |
| --- | --- | --- | --- |
| `api_key` | `DAILY_API_KEY` | | required |
| `room_url` | `DAILY_ROOM_URL` | create one | use this room; it is never deleted |
| `room_ttl_s` | `DAILY_ROOM_TTL` | `7200` | lifetime of a created room, in seconds |
| `keep_room` | `--keep-room` flag | `False` | keep a created room on exit |
| `public_url` | `PUBLIC_URL` | quick tunnel | phone calls only |
| `port` | `PORT` | `8080` | phone calls only |

## Lower-level pieces

`serve_room`, `DailyBot` and `DailyTransport` let you run the room yourself. See the
[API reference](https://anysfu.shipvoice.dev/docs/api/daily/).

## If it doesn't work

- **The agent exits after two hours:** the room expired. Raise `DAILY_ROOM_TTL` or set
  `DAILY_ROOM_URL`.

Next: give each phone call a room of its own, with transfer, keypad and calling out, on
[Phone calls on Daily](phone-daily.md).
