# Transfer, hang up and keypad

On Daily phone calls, LiveKit's own phone code acts on the Twilio call. Its transfer,
outbound and hang-up examples run unchanged.

| In your agent | What happens |
| --- | --- |
| `ctx.transfer_sip_participant(p, "+15551234567")` (or `tel:`, `sip:`) | Daily sends a SIP REFER, Twilio dials the target and the agent leaves |
| `ctx.delete_room()`, `EndCallTool` | the call ends and its room is deleted |
| `ctx.room.local_participant.publish_dtmf(...)` | the caller hears the keypad tones |
| `ctx.room.on("sip_dtmf_received", ...)` | you get the digits the caller presses |
| `ctx.api.sip.create_sip_participant(...)` | on a call you placed, returns once they answered |

These are not available on Cloudflare phone calls yet; there they do nothing, as in a
LiveKit test job.

## Transfer

```python
@function_tool()
async def transfer_to_human(self, context: RunContext) -> str:
    """Transfer the caller to a person."""
    job_ctx = get_job_context()
    caller = next(iter(job_ctx.room.remote_participants.values()))
    await context.session.say("Transferring you now.", allow_interruptions=False)
    await job_ctx.transfer_sip_participant(caller, os.environ["TRANSFER_TO"])
    return "The call was transferred."
```

If the REFER can't be sent, Twilio's REST API moves the call instead (with Twilio
credentials set). If nobody picks up, the caller hears "Sorry, they didn't answer" and the
call ends. `DAILY_PHONE_ALLOW` limits where calls can be transferred.

## Hang up

```python
@function_tool()
async def end_call(self, context: RunContext) -> None:
    """End the call after saying goodbye."""
    await context.session.say("Goodbye!", allow_interruptions=False)
    await get_job_context().delete_room()
```

The agent leaves and the room is deleted. With Twilio credentials set, the Twilio call is
completed too.

## Keypad digits

```python
@ctx.room.on("sip_dtmf_received")
def on_dtmf(ev: rtc.SipDTMF):
    print("caller pressed", ev.digit)
```

## For transport authors

A transport adds these controls by passing a `CallControl` to `CallRunner.run_call` or
`spawn_call`, and makes the room emit digits with `CallRunner.send_dtmf(name, digit)`:

```python
class CallControl(Protocol):
    async def transfer(self, to: str) -> None: ...
    async def hangup(self) -> None: ...
    async def send_dtmf(self, digits: str) -> None: ...
    async def sip_participant(self, call_to: str) -> str: ...
```

Each runs on the loop that owns the call's transport.
