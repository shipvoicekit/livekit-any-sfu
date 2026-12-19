<p align="center">
  <img src="https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/docs/assets/components.png" alt="livekit-any-sfu components: SFU transports, audio I/O, call runner and stats between your SFU and your LiveKit agent" width="100%">
</p>

<h3 align="center">Run your LiveKit agent on any SFU. Change one line.</h3>

<p align="center">
  <a href="https://pypi.org/project/livekit-any-sfu/"><img src="https://img.shields.io/pypi/v/livekit-any-sfu?style=flat-square&labelColor=0d1117&color=79c0ff" alt="PyPI"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-79c0ff?style=flat-square&labelColor=0d1117" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/livekit--agents-1.9.x-d2a8ff?style=flat-square&labelColor=0d1117" alt="livekit-agents 1.9.x">
  <img src="https://img.shields.io/badge/transports-pluggable-7ee787?style=flat-square&labelColor=0d1117" alt="Pluggable transports">
  <img src="https://img.shields.io/badge/license-Apache--2.0-f2cc60?style=flat-square&labelColor=0d1117" alt="Apache-2.0 license">
</p>

You've built a voice agent with [LiveKit Agents](https://github.com/livekit/agents). This lets
you run it on the media server you already use. Your agent code doesn't change: same
`AgentServer`, `AgentSession`, plugins and tools. A small **transport** moves the audio
between your SFU and your agent. Cloudflare Realtime SFU works today, and more are coming.

## How it works

![A phone call through the usual LiveKit path and through livekit-any-sfu with Cloudflare, with the same agent](https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/docs/assets/phone-story.png)

LiveKit Agents still runs your agent. The audio just takes a different road. Here's what a
phone call looks like on Cloudflare compared to the usual LiveKit setup:

| Usual LiveKit setup | With livekit-any-sfu on Cloudflare |
| --- | --- |
| Twilio SIP trunk to LiveKit SIP | Twilio `<Dial><Sip>` to Cloudflare SIP dial-in |
| Caller joins a LiveKit room | Caller is a track on Cloudflare Realtime SFU |
| Your agent joins the room | Two WebSocket adapters stream audio to and from your agent |
| `AgentSession`, plugins, tools | Same as before |

## Transports

| SFU | Status |
| --- | --- |
| Cloudflare Realtime SFU | available |
| Daily, WHIP / WHEP, mediasoup, Janus, Vonage Video | planned |

Want another one? Open an issue, or see *Adding a transport* below.

## Quickstart

Take the [LiveKit agent starter](https://github.com/livekit-examples/agent-starter-python/blob/main/src/agent.py)
and change the last line:

```diff
+from livekit_any_sfu.transports import cloudflare
 ...
 if __name__ == "__main__":
-    cli.run_app(server)
+    cloudflare.run_app(server)
```

Then run it:

```sh
pip install livekit-any-sfu livekit-plugins-openai livekit-plugins-silero python-dotenv
curl -O https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/examples/cloudflare/agent.py
export CF_APP_ID=... CF_APP_SECRET=... OPENAI_API_KEY=...   # Cloudflare > Realtime > Serverless SFU
python agent.py                                              # open the URL it prints, press Start call
```

Cloudflare needs to reach your machine over https. Set `PUBLIC_URL`, or install
[cloudflared](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/)
and you'll get a quick tunnel automatically.

## Phone calls

Want your agent on a phone number? It uses Cloudflare's
[SIP dial-in](https://developers.cloudflare.com/realtime/sfu/features/sip/) (beta), and your
`agent.py` stays the same:

```sh
python agent.py phone-setup   # creates the SIP address, saves it to .env, prints the SIP URI
python agent.py start         # takes browser and phone calls
```

Point your Twilio number at the SIP URI it prints. You can paste the TwiML Bin it prints, or
set the number's voice URL to `<PUBLIC_URL>/sip/twiml/<CF_SIP_TWIML_TOKEN>`. Your agent sees
the caller's number in `sip.phoneNumber`, just like on LiveKit SIP.

It's a beta, so it's inbound only: no DTMF, transfer or dial-out yet.

In our tests with OpenAI STT, LLM and TTS, the agent answered in about 1.9 s on browser calls
and 3.1 s on phone calls (p50).

## Good to know

- Calls run in this process. There's no dispatch across machines.
- Room features like noise cancellation, data streams and RPC are ignored on a call.
- It leans on LiveKit internals, so it pins `livekit-agents>=1.9.2,<1.10`.

<details>
<summary><b>Adding a transport</b></summary>

A transport is a folder in `livekit_any_sfu/transports/` with two pieces:

1. Something that turns a call into a `Transport`. You push caller audio into a
   `PcmAudioInput` and send out the frames a `PcmAudioOutput` gives you.
2. A `run_app(server)` that calls `CallRunner(server).spawn_call(call_id, transport)` for each
   call.

Copy `transports/cloudflare/` as a starting point, and add an example and tests with a fake SFU.
</details>

<details>
<summary><b>Troubleshooting</b></summary>

- **`PUBLIC_URL is not set`**: Cloudflare needs an https URL. Install cloudflared or set `PUBLIC_URL`.
- **The call never connects**: your proxy has to pass WebSocket upgrades on `/cf-adapter/`.
- **The agent goes quiet**: the SFU closed a socket and the call ended. Start a new one.
</details>

## Develop

```sh
git clone https://github.com/shipvoicekit/livekit-any-sfu && cd livekit-any-sfu
uv sync --all-packages && uv run pytest   # runs full calls against a fake SFU, no keys needed
```

## Credits

Built on [LiveKit Agents](https://github.com/livekit/agents) and
[Cloudflare Realtime SFU](https://developers.cloudflare.com/realtime/sfu/). Apache-2.0, see
[LICENSE](https://github.com/shipvoicekit/livekit-any-sfu/blob/main/LICENSE).
