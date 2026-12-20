# Daily and Twilio

The Daily transport answers your own Twilio number. Each call gets a new private Daily room
with SIP dial-in; the agent joins it, Twilio sends the call there, and the room is deleted
when the call ends. Calls run side by side, one room each.

```
phone -> Twilio number -> voice URL (your server) -> Daily room for this call -> your agent
```

## Set up

```sh
python agent.py phone-setup
```

It saves a `DAILY_PHONE_TOKEN` to `.env` and prints the voice URL. In the Twilio console,
set the number's voice URL (HTTP POST) to:

```
<PUBLIC_URL>/daily/twilio/voice/<DAILY_PHONE_TOKEN>
```

Use a stable `PUBLIC_URL`: a quick tunnel's URL changes on every start. Set
`TWILIO_AUTH_TOKEN` and Twilio's request signature is checked too. Nothing is bought or
changed at Twilio.

## Run

```sh
python agent.py start
```

It serves the browser room and answers phone calls. The caller's number is in
`sip.phoneNumber` and the number they called in `sip.trunkPhoneNumber`.

## Call someone

Set `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN` (or `TWILIO_API_KEY` and `TWILIO_API_SECRET`)
and `TWILIO_PHONE_NUMBER`. Then, while the agent runs:

```sh
python agent.py dial +15551234567
```

The agent waits in a fresh room, Twilio rings the number from `TWILIO_PHONE_NUMBER`, and the
job starts when they answer, with `ctx.job.metadata` set to `{"phone_number": "+15551234567"}`.
`--metadata '{...}'` sets other metadata. The same request is
`POST /daily/twilio/dial/<DAILY_PHONE_TOKEN>`.

In the entrypoint, LiveKit's outbound code returns once they answered:

```python
phone_number = json.loads(ctx.job.metadata or "{}").get("phone_number")
if phone_number:
    await ctx.api.sip.create_sip_participant(
        api.CreateSIPParticipantRequest(
            room_name=ctx.room.name,
            sip_trunk_id=os.environ.get("SIP_OUTBOUND_TRUNK_ID", ""),
            sip_call_to=phone_number,
            participant_identity=phone_number,
            wait_until_answered=True,
        )
    )
```

## Limits

| Variable | |
| --- | --- |
| `DAILY_PHONE_ALLOW` | number prefixes calls and transfers may go to, for example `+1,+44`; unset allows any |
| `DAILY_PHONE_MAX_CALL_S` | the longest call, in seconds (default 3600) |

An outgoing call rings for 30 seconds. A room nobody dialed into is deleted after 60 seconds.

## Example

[`examples/daily/phone_agent.py`](../../examples/daily/phone_agent.py) answers and places
calls, transfers callers to `TRANSFER_TO` and hangs up. See
[Transfer, hang up and keypad](phone-controls.md).
