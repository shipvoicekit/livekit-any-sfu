> [!IMPORTANT]
> **livekit-any-sfu now lives in ShipVoice, as Any SFU.** New work happens in
> [shipvoicekit/shipvoice](https://github.com/shipvoicekit/shipvoice), and the docs are at
> [docs.shipvoice.dev](https://docs.shipvoice.dev/anysfu/daily/web-browser).
>
> ```sh
> pip install "shipvoice[anysfu]"   # or shipvoice[cloudflare], shipvoice[daily]
> ```
>
> ```python
> from shipvoice.anysfu.transports import cloudflare  # or daily
> ```

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/docs/assets/logo/lockup-dark.svg">
    <img src="https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/docs/assets/logo/lockup-light.svg" alt="livekit-any-sfu" width="420">
  </picture>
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

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/docs/assets/diagrams/overview-dark.png">
    <img src="https://raw.githubusercontent.com/shipvoicekit/livekit-any-sfu/main/docs/assets/diagrams/overview.png" alt="A caller in a browser or on a phone reaches your SFU. In one Python process, the livekit-any-sfu transport feeds AgentSession input and output to your unchanged LiveKit agent." width="100%">
  </picture>
</p>

## Try it

Take the [LiveKit agent starter](https://github.com/livekit-examples/agent-starter-python/blob/main/src/agent.py)
and change the last line:

```diff
+from livekit_any_sfu.transports import daily   # or cloudflare
 ...
 if __name__ == "__main__":
-    cli.run_app(server)
+    daily.run_app(server)                       # or cloudflare.run_app(server)
```

```sh
pip install "livekit-any-sfu[daily]" livekit-plugins-openai livekit-plugins-silero python-dotenv
export DAILY_API_KEY=... OPENAI_API_KEY=...
python agent.py   # open the link it prints and start talking
```

## Docs

On [anysfu.shipvoice.dev](https://anysfu.shipvoice.dev), and in [docs/guide](docs/guide/README.md):

| | |
| --- | --- |
| Start here | [Introduction](docs/guide/introduction.md), [Architecture](docs/guide/architecture.md), [Limits](docs/guide/limits.md) |
| Guides | Cloudflare: [browser calls](docs/guide/cloudflare.md), [phone calls](docs/guide/phone-cloudflare.md). Daily: [browser calls](docs/guide/daily.md), [phone calls](docs/guide/phone-daily.md). Then [Production](docs/guide/production.md), [Write your own transport](docs/guide/custom-transport.md) |
| Compare | [Features, prices and latency](docs/guide/compare.md) |
| Reference | [Commands](docs/guide/commands.md), [Environment variables](docs/guide/environment.md), [Phone controls](docs/guide/phone-controls.md), [Call stats](docs/guide/call-stats.md), [API](https://anysfu.shipvoice.dev/docs/api/core/), [Changelog](CHANGELOG.md) |

## Build with it

<details>
<summary><b>Ideas to start from, or build your own</b></summary>

![Build anything. Your way.](docs/assets/builds.png)

These ideas are only starting points. Build anything of your own with the package: mix
transports, models and tools however you like, there's no single right way. Build it in your
own repo with `livekit-any-sfu` as a dependency, then add it to [BUILDS.md](BUILDS.md).

| Idea | One line |
| --- | --- |
| [Phone receptionist that transfers to a person](docs/ideas/phone-receptionist.md) | Answers a business's calls and hands callers to a real person |
| [Call-me-back reminder bot](docs/ideas/call-me-back.md) | Calls people back at the time they asked for |
| [Same agent on three transports, latency compared](docs/ideas/three-transports.md) | One agent, three media servers, measured side by side |
| [A new transport: WHIP, Janus or Vonage](docs/ideas/new-transport.md) | Your media server, with an unchanged LiveKit agent |
| [Live captions and translation](docs/ideas/live-captions.md) | Both sides' words on screen as they speak, in any language (coming in 0.6) |
| [See-my-screen help desk](docs/ideas/see-my-screen.md) | A support agent that looks at what the user shares (coming in 0.6) |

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
