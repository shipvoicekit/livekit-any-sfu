# Write your own transport

A transport is a small class. Your agent, `CallRunner` and the audio classes do the rest.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/guide-custom-transport-dark.png">
  <img src="../assets/diagrams/guide-custom-transport.png" alt="The five pieces of a transport: the Transport protocol, PcmAudioInput, PcmAudioOutput, PcmFormat and CallRunner, wrapped in your own run_app." width="1000">
</picture>

## The contract

`livekit_any_sfu.Transport` is a protocol with four attributes and one method:

```python
class Transport(Protocol):
    audio_input: PcmAudioInput  # caller audio, pushed in by you
    audio_output: PcmAudioOutput  # agent audio, handed to your send function
    stats: CallStats
    closed: asyncio.Event  # set it when the SFU side ends the call

    async def aclose(self) -> None: ...
```

- **`PcmAudioInput`** takes signed 16-bit PCM in the format you give it (`PcmFormat`), and
  downmixes and resamples it for the agent. Call `push_pcm(pcm, seq)` from any thread.
- **`PcmAudioOutput`** gives you fixed-size PCM frames in your format, paced in real time,
  through an async `send(frame)` you pass in. Barge-in drops what is not sent yet. If `send`
  raises `ConnectionError`, the output stops.

## A skeleton

```python
import asyncio

from livekit_any_sfu import CallStats, PcmAudioInput, PcmAudioOutput, PcmFormat

FMT = PcmFormat(sample_rate=48000, channels=1, frame_ms=20)


class MyTransport:
    def __init__(self, conn) -> None:
        self.conn = conn  # your SFU connection for this call
        self.stats = CallStats()
        self.closed = asyncio.Event()
        self.audio_input = PcmAudioInput(FMT, stats=self.stats.inbound)
        self.audio_output = PcmAudioOutput(conn.send, FMT, stats=self.stats.outbound)

    def on_audio(self, pcm: bytes, seq: int = 0) -> None:
        self.audio_input.push_pcm(pcm, seq)  # from the SFU, any thread

    async def aclose(self) -> None:
        self.closed.set()
        self.audio_input.close()
        await self.audio_output.aclose()
        await self.conn.close()
```

## Running calls

`CallRunner` starts your `AgentServer` in this process and runs its entrypoint once per
call:

```python
from livekit_any_sfu.runner import Caller, CallRunner

runner = CallRunner(server)
await runner.start()

# for each call:
runner.spawn_call(call_id, MyTransport(conn), caller=Caller(identity="caller-1"))

# on shutdown:
await runner.aclose()
```

`call_id` must be unique among live calls; it becomes the job's room name. `caller` sets who
the job's remote participant is, so `ctx.wait_for_participant()` returns them. For a phone
call, pass `Caller(..., kind=rtc.ParticipantKind.PARTICIPANT_KIND_SIP,
attributes={"sip.phoneNumber": "+15551234567"})` and a `control` that implements
[`CallControl`](phone-controls.md#for-transport-authors).

Finally, wrap it in a `run_app(server)` that reads its settings from the environment, as the
Cloudflare and Daily transports do.

## Start from an existing one

- `transports/cloudflare/`: a server the SFU connects to.
- `transports/daily/`: a client that joins a room.

Add tests with a fake of your SFU and an example under `examples/<name>/`. See
[CONTRIBUTING.md](../../CONTRIBUTING.md#adding-a-transport), and open an issue with the
"New transport" form to talk the design through. The
[new transport idea](../ideas/new-transport.md) lists SFUs people have asked for.
