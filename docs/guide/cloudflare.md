# Cloudflare Realtime SFU

The Cloudflare transport serves your agent on
[Cloudflare Realtime SFU](https://developers.cloudflare.com/realtime/sfu/) (the Serverless
SFU). A browser publishes its microphone to the SFU; Cloudflare's WebSocket adapters stream
that track to your server as PCM and stream the agent's voice back as a new track.

```python
from livekit_any_sfu.transports import cloudflare

if __name__ == "__main__":
    cloudflare.run_app(server)  # in place of cli.run_app(server)
```

## Set up

1. In the Cloudflare dashboard, open **Realtime > Serverless SFU** and create an app.
2. Set `CF_APP_ID` and `CF_APP_SECRET`.
3. Give the server a public https URL: set `PUBLIC_URL`, or install cloudflared and leave it
   unset for a quick tunnel.
4. Run `python agent.py`, open the URL it prints and press **Start call**.

## How a call runs

```
browser mic -> Cloudflare SFU -> egress adapter (WebSocket) -> your agent
your agent  -> ingest adapter (WebSocket) -> new SFU track  -> browser
```

The adapters carry 48 kHz stereo 16-bit PCM in 20 ms frames, wrapped in Cloudflare's
adapter packets. Each browser call runs your entrypoint once, and calls run side by side.

With `CF_TRANSPORT=webrtc` the agent instead joins the SFU as a WebRTC peer itself, with no
adapters and no public URL. See [WebSocket adapters or WebRTC](cloudflare-connection.md) for
the measurements and when to use each.

The test page at `/` shows live stats: the browser's WebRTC numbers, the agent's per-turn
latency and the audio in each direction.

## Options

`run_app` takes keyword arguments; each falls back to an environment variable.

| Argument | Environment | Default | |
| --- | --- | --- | --- |
| `app_id` | `CF_APP_ID` | | required |
| `app_secret` | `CF_APP_SECRET` | | required |
| `public_url` | `PUBLIC_URL` | quick tunnel | https URL that reaches this server |
| `port` | `PORT` | `8080` | |
| `host` | | `0.0.0.0` | |
| `tunnel` | | `True` | start a quick tunnel when `PUBLIC_URL` is unset |
| `playground` | | `True` | serve the test page at `/` |

## Your own server

`create_app(server, public_url=...)` returns the same server as an aiohttp app, to mount in
your own. Its HTTP API, used by the test page:

| Endpoint | |
| --- | --- |
| `POST /api/publish {sdp, mid}` | publish the browser's mic; returns `{sessionId, answer}` |
| `POST /api/call {sessionId}` | create the agent's track; returns `{callId, offer}` |
| `POST /api/answer {callId, sdp}` | send the browser's answer; the entrypoint starts |
| `GET /api/stats?callId=` | live call stats |
| `POST /api/hangup {callId}` | end the call |

Cloudflare's adapters connect to WebSocket endpoints under `/cf-adapter/`, so a proxy in
front of the server has to pass WebSocket upgrades there. For lower-level control,
`CloudflareAdapters` and `CloudflareTransport` are documented in the
[API reference](https://anysfu.shipvoice.dev/docs/api/cloudflare/).

## Phone calls

The same file answers a phone number through Cloudflare SIP dial-in (beta). See
[Cloudflare and Twilio](phone-cloudflare.md).
