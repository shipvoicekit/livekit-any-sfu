# Browser calls on Cloudflare

Run your agent on [Cloudflare Realtime SFU](https://developers.cloudflare.com/realtime/sfu/)
(the Serverless SFU) and talk to it from a browser.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/guide-cloudflare-dark.png">
  <img src="../assets/diagrams/guide-cloudflare.png" alt="Steps of a Cloudflare browser call: start the agent, open the test page, the browser publishes its mic, starts the call, the agent answers, hang up." width="1000">
</picture>

## 1. Change one line

Take the [LiveKit agent starter](https://github.com/livekit-examples/agent-starter-python/blob/main/src/agent.py),
or any agent built with `AgentServer`:

```diff
+from livekit_any_sfu.transports import cloudflare
 ...
 if __name__ == "__main__":
-    cli.run_app(server)
+    cloudflare.run_app(server)
```

## 2. Create a Cloudflare app

In the Cloudflare dashboard, open **Realtime > Serverless SFU** and create an app. Put its id
and secret in `.env`, next to your model keys:

```sh
CF_APP_ID=...
CF_APP_SECRET=...
OPENAI_API_KEY=...
```

## 3. Run it

```sh
pip install livekit-any-sfu livekit-plugins-openai livekit-plugins-silero python-dotenv
curl -O https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/examples/cloudflare/agent.py
python agent.py
```

Cloudflare connects to your machine over https. Set `PUBLIC_URL`, or install
[cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/)
and a quick tunnel starts for you. Open the URL it prints and press **Start call**.

Each browser call runs your entrypoint once, and calls run side by side. The test page shows
live stats: the browser's WebRTC numbers, the agent's per-turn latency and the audio in each
direction.

## WebSocket adapters or WebRTC

By default Cloudflare's WebSocket adapters carry the audio to your server as PCM. With
`CF_TRANSPORT=webrtc` the agent joins the SFU as a WebRTC peer instead, and needs no public
URL:

```sh
pip install "livekit-any-sfu[webrtc]"   # Python 3.12 or newer
CF_TRANSPORT=webrtc python agent.py
```

Nothing else in your agent changes.

- **Browser calls:** WebRTC answered about 0.2 s sooner in our tests, needs no public URL
  and moves about 1/40th of the audio bandwidth.
- **Phone calls:** work on both. In WebRTC mode the agent pulls the caller's phone track
  like a browser mic, but Cloudflare still announces each call with a webhook, so phone
  calls need a public URL either way.
- **Video, or the tightest CPU budget:** keep the WebSocket adapters. Video runs only on
  them today, and they use the least CPU per call.

[Architecture](architecture.md) shows both paths; [Compare](compare.md) has the numbers.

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
your own. It takes `transport=` too. Its HTTP API, used by the test page:

| Endpoint | |
| --- | --- |
| `POST /api/publish {sdp, mid}` | publish the browser's mic; returns `{sessionId, answer}` |
| `POST /api/call {sessionId}` | create the agent's track; returns `{callId, offer}` |
| `POST /api/answer {callId, sdp}` | send the browser's answer; the entrypoint starts |
| `GET /api/stats?callId=` | live call stats |
| `POST /api/hangup {callId}` | end the call |

Cloudflare's adapters connect to WebSocket endpoints under `/cf-adapter/`, so a proxy in
front of the server has to pass WebSocket upgrades there. For lower-level control,
`CloudflareAdapters` and `CloudflareTransport` are in the
[API reference](https://anysfu.shipvoice.dev/docs/api/cloudflare/).

## If it doesn't work

- **`PUBLIC_URL is not set`:** set it, or install cloudflared for a quick tunnel.
- **`missing CF_APP_ID, CF_APP_SECRET`:** create the app in Realtime > Serverless SFU and
  set both.
- **The call never connects:** a proxy in front of the server isn't passing WebSocket
  upgrades on `/cf-adapter/`.
- **The agent goes quiet:** the SFU closed a socket and the call ended. Start a new call.

Next: answer a phone number with the same file, on [Phone calls on Cloudflare](phone-cloudflare.md).
