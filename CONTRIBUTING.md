# Contributing

Thanks for helping. Bug reports, fixes, docs and new transports are all welcome.

## Set up

You need Python 3.10+ and [uv](https://docs.astral.sh/uv/).

```sh
git clone https://github.com/shipvoicekit/livekit-any-sfu && cd livekit-any-sfu
uv sync --all-packages
uv run pytest                                  # full calls against fake SFUs, no keys needed
uv run ruff check . && uv run ruff format .    # lint and format
```

CI runs the same on Python 3.10 and 3.13, and again on the oldest and newest
`livekit-agents` 1.9.x the package accepts.

## How the code fits together

- `runner.py` runs an unchanged LiveKit `AgentServer` entrypoint once per call, as a LiveKit
  fake job. It leans on LiveKit internals; `tests/test_livekit_internals.py` fails first when
  a LiveKit release moves them.
- `audio.py` and `session.py` move PCM between a call and an `AgentSession`.
- `transports/<name>/` turns one SFU's calls into a `Transport` and has a `run_app(server)`.

The tests never touch a real SFU, phone network or model. They use fakes for the SFU
(Cloudflare, daily-python, Twilio) and LiveKit's own `AgentServer`, so they run anywhere.

## Adding a transport

1. Copy `transports/cloudflare/` (a server the SFU connects to) or `transports/daily/` (a
   client that joins a room).
2. Turn each call into a `Transport`: push caller audio into a `PcmAudioInput`, send the
   frames a `PcmAudioOutput` gives you.
3. Write `run_app(server)` that calls `CallRunner(server).spawn_call(call_id, transport)` for
   each call.
4. Add tests with a fake of the SFU, an example under `examples/<name>/`, a page under
   [docs/guide](docs/guide/README.md) and a column in the table in
   [docs/guide/compare.md](docs/guide/compare.md).

Open an issue with the "New transport" form first if you'd like to talk the design through.

## Builds

Built something with the package? Add it to [BUILDS.md](BUILDS.md); ideas are in
[docs/ideas](docs/ideas/).

## Live tests

Optional. If you test against a real SFU or phone number, use your own keys in an
`examples/*/.env` (git ignores it) and say in the PR what you ran and what you measured.
Never paste API keys, phone tokens or anyone's phone number into an issue, PR or log.

## Pull requests

- One topic per PR. Keep the diff small and the commit messages plain: what changed and why.
- Add a line under `## Unreleased` in `CHANGELOG.md` for anything a user would notice.
- Update the docs in [docs/guide](docs/guide/README.md) or the example when behaviour or
  settings change. Keep the README short; details go in the docs.
- `uv run pytest` and `uv run ruff check .` pass.

## Releases

Maintainers release by bumping `__version__`, dating the changelog section and pushing a
`vX.Y.Z` tag; the publish workflow uploads to PyPI.

## Code of conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md). By taking part you agree
to it.
