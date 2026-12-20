# Install

You need Python 3.10 or newer.

```sh
pip install livekit-any-sfu                 # Cloudflare Realtime SFU
pip install "livekit-any-sfu[daily]"        # adds Daily (daily-python 0.40.0)
```

The package brings `livekit-agents` (`>=1.9.2,<1.10`). Add the LiveKit plugins your agent uses
as usual, for example:

```sh
pip install livekit-plugins-openai livekit-plugins-silero python-dotenv
```

With uv:

```sh
uv add livekit-any-sfu
uv add "livekit-any-sfu[daily]"
```

## Optional: cloudflared

Cloudflare Realtime SFU connects to your machine, so the Cloudflare transport needs a public
https URL. Daily phone calls need one too, for Twilio. Set `PUBLIC_URL`, or install
[cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/)
and a quick tunnel starts for you when `PUBLIC_URL` is unset.

## Accounts

| Transport | What you need | Where |
| --- | --- | --- |
| Cloudflare Realtime SFU | an app id and secret (`CF_APP_ID`, `CF_APP_SECRET`) | Cloudflare dashboard > Realtime > Serverless SFU |
| Daily | an API key (`DAILY_API_KEY`) | Daily dashboard > Developers |

Phone calls also need a phone number at a provider such as Twilio. See
[Phone calls](phone-calls.md).

Next: [Quickstart](quickstart.md).
