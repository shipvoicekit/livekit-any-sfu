<p align="center">
  <img src="https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/docs/assets/components.png" alt="livekit-any-sfu components: SFU transports, audio I/O, call runner and stats between your SFU and your LiveKit agent" width="100%">
</p>

<h3 align="center">Run your LiveKit agent on any SFU. Change one line.</h3>

<p align="center">
  <a href="https://pypi.org/project/livekit-any-sfu/"><img src="https://img.shields.io/pypi/v/livekit-any-sfu?style=flat-square&labelColor=0d1117&color=79c0ff" alt="PyPI"></a>
  <a href="https://github.com/shipvoicekit/livekit-any-sfu/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/shipvoicekit/livekit-any-sfu/ci.yml?branch=main&style=flat-square&labelColor=0d1117&label=ci" alt="CI"></a>
  <img src="https://img.shields.io/badge/python-3.10%2B-79c0ff?style=flat-square&labelColor=0d1117" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/livekit--agents-1.9.x-d2a8ff?style=flat-square&labelColor=0d1117" alt="livekit-agents 1.9.x">
  <img src="https://img.shields.io/badge/transports-pluggable-7ee787?style=flat-square&labelColor=0d1117" alt="Pluggable transports">
  <img src="https://img.shields.io/badge/license-Apache--2.0-f2cc60?style=flat-square&labelColor=0d1117" alt="Apache-2.0 license">
</p>

You've built a voice agent with [LiveKit Agents](https://github.com/livekit/agents). This lets
you run it on the media server you already use. Your agent code doesn't change: same
`AgentServer`, `AgentSession`, plugins and tools. A small **transport** moves the audio
between your SFU and your agent. Cloudflare Realtime SFU and Daily work today, and more are
coming.

## How it works

LiveKit Agents still runs your agent. The audio just takes a different road.

<details>
<summary><b>See a phone call on LiveKit and on Cloudflare</b></summary>

<br>

The usual LiveKit setup:

![A phone call on LiveKit: Twilio Elastic SIP Trunk to LiveKit SIP, caller and agent are two participants in one room](https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/docs/assets/livekit-phone-call.png)

The same call with livekit-any-sfu on Cloudflare:

![A phone call on Cloudflare: Twilio Dial Sip to Cloudflare SIP dial-in, the caller is a track on the SFU, WebSocket adapters carry audio to livekit-any-sfu and the same LiveKit agent](https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/docs/assets/cloudflare-phone-call.png)

| Usual LiveKit setup | With livekit-any-sfu on Cloudflare |
| --- | --- |
| Twilio SIP trunk to LiveKit SIP | Twilio `<Dial><Sip>` to Cloudflare SIP dial-in |
| Caller joins a LiveKit room | Caller is a track on Cloudflare Realtime SFU |
| Your agent joins the room | Two WebSocket adapters stream audio to and from your agent |
| `AgentSession`, plugins, tools | Same as before |

</details>

## Transports

| SFU | Status |
| --- | --- |
| Cloudflare Realtime SFU | available |
| Daily | available |
| WHIP / WHEP, mediasoup, Janus, Vonage Video | planned |

Want another one? Open an issue, or see [Adding a transport](CONTRIBUTING.md#adding-a-transport).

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

### On Daily

Same agent, different last line:

```sh
pip install "livekit-any-sfu[daily]" livekit-plugins-openai livekit-plugins-silero python-dotenv
curl -O https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/examples/daily/agent.py
export DAILY_API_KEY=... OPENAI_API_KEY=...   # Daily dashboard > Developers
python agent.py                                # open the link it prints and start talking
```

It creates a private room, joins it as the agent, and deletes the room when you stop it. Your
agent connects out to Daily, so there's nothing to expose. In that room the agent talks to one
person at a time. Phone calls each get a room of their own (see *Phone calls*).

## Where the media runs

|  | LiveKit Cloud | Cloudflare Realtime SFU | Daily |
| --- | --- | --- | --- |
| Agent code change | none (the starter) | one line: `cloudflare.run_app(server)` | one line: `daily.run_app(server)` |
| Browser calls | yes | yes | yes |
| Phone in | LiveKit SIP and Phone Numbers | Cloudflare SIP dial-in (beta) through `phone-setup` | your Twilio number through `phone-setup` (Daily SIP dial-in) |
| DTMF | yes | not yet (Cloudflare SIP is inbound only) | yes, both ways (`sip_dtmf_received`, `publish_dtmf`) |
| Phone out, transfer | yes | not yet | yes, through your Twilio number (`dial`, SIP REFER) |
| Public URL for the agent | no | yes (a cloudflared tunnel if `PUBLIC_URL` is unset) | only for phone calls |
| Media price | $0.0005 per participant minute (Ship plan) | $0.05 per GB sent to clients | $0.00099 per participant minute, audio only |
| Free each month | 5,000 WebRTC minutes (Build plan) | 1,000 GB | 10,000 participant minutes |

Prices from each vendor's pricing page, December 2026. Check them before you plan costs. Your
agent runs on your own machine here, so agent hosting isn't part of these numbers. Daily
bills at the audio-only rate while nobody in the room sends video.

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

<details>
<summary><b>Phone calls on Daily</b></summary>

<br>

The Daily transport answers your own Twilio number. Each call gets a new private Daily room
with SIP dial-in, the agent joins it, and Twilio sends the call there. Calls run side by side,
one room each, and each room is deleted when its call ends. `agent.py` stays the same:

```sh
python agent.py phone-setup   # saves DAILY_PHONE_TOKEN to .env and prints the voice URL
python agent.py start         # takes the browser room and phone calls
```

Set your Twilio number's voice URL (HTTP POST) to
`<PUBLIC_URL>/daily/twilio/voice/<DAILY_PHONE_TOKEN>`. Use a stable `PUBLIC_URL`, since a quick
tunnel's URL changes on every start. Set `TWILIO_AUTH_TOKEN` and Twilio's request signature is
checked too.

Your agent sees the caller's number in `sip.phoneNumber` and the number they called in
`sip.trunkPhoneNumber`. Keypad presses arrive as LiveKit SIP sends them:

```python
@ctx.room.on("sip_dtmf_received")
def on_dtmf(ev: rtc.SipDTMF):
    print("caller pressed", ev.digit)
```

LiveKit's own phone code works on these calls, so its outbound and transfer examples run
unchanged:

| In your agent | What happens |
| --- | --- |
| `ctx.transfer_sip_participant(p, "+1...")` (or `sip:...`) | Daily sends a SIP REFER, Twilio dials the target, the agent leaves; if nobody picks up, the caller hears "Sorry, they didn't answer" |
| `ctx.delete_room()`, `EndCallTool` | the call ends and its room is deleted |
| `ctx.room.local_participant.publish_dtmf(...)` | the caller hears the keypad tones |
| `ctx.api.sip.create_sip_participant(...)` | on a call you placed, returns once they answered |

To call someone, set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` (or `TWILIO_API_KEY` and
`TWILIO_API_SECRET`) and `TWILIO_PHONE_NUMBER`, then, while the agent runs:

```sh
python agent.py dial +15551234567   # or POST /daily/twilio/dial/<DAILY_PHONE_TOKEN>
```

The agent waits in a fresh room, Twilio rings the number, and the job starts when they answer,
with `ctx.job.metadata` set to `{"phone_number": "+15551234567"}`. `DAILY_PHONE_ALLOW`
(`+1,+44`) limits who can be called or transferred to, and `DAILY_PHONE_MAX_CALL_S` caps a
call. [`examples/daily/phone_agent.py`](examples/daily/phone_agent.py) has all of it.

In our tests (a Twilio number, OpenAI STT, LLM and TTS), callers heard the agent answer in
about 2 to 2.5 s (p50), two calls at once worked, and a transferred caller reached the new
number in about 2 s. Daily bills its SIP minutes (about $0.003 to $0.02 a minute), on top of
Twilio's; a transfer may add a one-time Daily SIP REFER fee.
</details>

## Good to know

- Calls run in this process. There's no dispatch across machines.
- Room features like noise cancellation, data streams and RPC are ignored on a call.
- It leans on LiveKit internals, so it pins `livekit-agents>=1.9.2,<1.10`.

<details>
<summary><b>Troubleshooting</b></summary>

- **`PUBLIC_URL is not set`**: Cloudflare needs an https URL. Install cloudflared or set `PUBLIC_URL`.
- **The call never connects**: your proxy has to pass WebSocket upgrades on `/cf-adapter/`.
- **The agent goes quiet**: the SFU closed a socket and the call ended. Start a new one.
</details>

## Build with it

<details>
<summary><b>Ideas to build, from a first project to a new transport</b></summary>

Each idea is a problem and what "done" looks like, not a recipe. There's no single right way:
mix transports, models and tools however you like. Build it in your own repo with `livekit-any-sfu` as a dependency, then add it to
[BUILDS.md](BUILDS.md).

| Idea | One line | Difficulty |
| --- | --- | --- |
| [Phone receptionist that transfers to a person](docs/ideas/phone-receptionist.md) | Answers a business's calls and hands callers to a real person | Starter |
| [Call-me-back reminder bot](docs/ideas/call-me-back.md) | Calls people back at the time they asked for | Intermediate |
| [Same agent on three transports, latency compared](docs/ideas/three-transports.md) | One agent, three media servers, measured side by side | Intermediate |
| [A new transport: WHIP, Janus or Vonage](docs/ideas/new-transport.md) | Your media server, with an unchanged LiveKit agent | Advanced |
| [Live captions and translation](docs/ideas/live-captions.md) | Both sides' words on screen as they speak, in any language | coming in 0.5 |
| [See-my-screen help desk](docs/ideas/see-my-screen.md) | A support agent that looks at what the user shares | coming in 0.5 |

</details>

## Develop

```sh
git clone https://github.com/shipvoicekit/livekit-any-sfu && cd livekit-any-sfu
uv sync --all-packages && uv run pytest   # runs full calls against a fake SFU, no keys needed
```

See [CONTRIBUTING.md](CONTRIBUTING.md) to send a fix or add a transport. Questions go to
[Discussions](https://github.com/shipvoicekit/livekit-any-sfu/discussions), security reports
to [SECURITY.md](SECURITY.md).

## Credits

Built on [LiveKit Agents](https://github.com/livekit/agents) and
[Cloudflare Realtime SFU](https://developers.cloudflare.com/realtime/sfu/) and
[daily-python](https://github.com/daily-co/daily-python). Apache-2.0, see
[LICENSE](https://github.com/shipvoicekit/livekit-any-sfu/blob/main/LICENSE).
