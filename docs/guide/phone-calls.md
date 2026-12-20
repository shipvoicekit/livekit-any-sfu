# Phone calls

The agent file you run for browser calls can answer a phone number too. You don't change
`agent.py`: you run `phone-setup` once, point your number at what it prints, and `start` then
takes browser and phone calls.

```sh
python agent.py phone-setup
python agent.py start
```

## How a call reaches your agent

Each call runs your entrypoint once, as its own job. The caller is the job's remote
participant, of kind SIP, with the same attributes LiveKit SIP sets:

| Attribute | |
| --- | --- |
| `sip.phoneNumber` | the caller's number |
| `sip.trunkPhoneNumber` | the number they called (Daily, and Cloudflare through the voice URL) |

So code like this works unchanged:

```python
participant = await ctx.wait_for_participant()
if participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP:
    number = participant.attributes.get("sip.phoneNumber")
```

## Which SFU

| | Cloudflare | Daily |
| --- | --- | --- |
| Route | your provider to Cloudflare SIP dial-in (beta) | your Twilio number to a Daily room per call |
| Providers | Twilio, Telnyx or any that can dial SIP over TLS | Twilio |
| Answer calls | yes | yes |
| Keypad digits | not yet | both ways |
| Transfer | not yet | yes |
| Call out | not yet | yes |
| Calls at once | side by side | side by side, one room each |

- [Cloudflare and Twilio](phone-cloudflare.md)
- [Daily and Twilio](phone-daily.md)
- [Transfer, hang up and keypad](phone-controls.md)

## Latency

In our tests with OpenAI STT, LLM and TTS, callers heard the agent answer in about 3.1 s on
Cloudflare and about 2 to 2.5 s on Daily (p50). Your models and region change these numbers;
[call stats](call-stats.md) show your own.

## Costs

Your phone provider bills its minutes. Daily also bills its SIP minutes (about $0.003 to
$0.02 a minute), and a transfer may add a one-time Daily SIP REFER fee. Check each vendor's
pricing page.
