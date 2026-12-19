# Phone receptionist that transfers to a person

**Transport:** Daily + your Twilio number. **Difficulty:** Starter.

## The problem

A small business misses calls. It wants a voice agent that answers every call, handles the
easy questions (hours, address, prices, booking), and hands the caller to a real person when
they ask for one or the agent can't help.

## How it fits together

![A caller rings a Twilio number; Twilio sends the call to a Daily room; the LiveKit agent answers there and, when asked, transfers the caller back through Twilio to a person's phone](../assets/ideas/phone-receptionist.png)

1. The caller rings your Twilio number. Its voice URL points at the agent's server.
2. The server makes a private Daily room with SIP dial-in and Twilio sends the call there.
3. Your LiveKit agent runs once for the call, with the caller as a SIP participant
   (`sip.phoneNumber` is who called).
4. When the caller asks for a person, a tool calls `ctx.transfer_sip_participant(...)`.
   Daily hands the call back to Twilio, which rings the person's phone, and the agent leaves.

## Parts of the package it uses

- `livekit_any_sfu.transports.daily.run_app(server)` in place of `cli.run_app(server)`.
- `python agent.py phone-setup` once, to get the Twilio voice URL.
- LiveKit's own `ctx.transfer_sip_participant` and `EndCallTool`, unchanged.
- `DAILY_PHONE_ALLOW` so the agent can only transfer to numbers you allow.
- Start from [`examples/daily/phone_agent.py`](../../examples/daily/phone_agent.py).

## What "done" looks like

- You call the number from your phone and the agent greets you within about 3 seconds.
- It answers three questions from a short business FAQ in its instructions.
- You say "can I talk to someone?" and your second phone rings; you're connected.
- If nobody picks up, the caller hears that and the call ends cleanly.
- Your README shows how to run it and has a short recording of a call.

## Stretch goals

- Keypad menu: "press 1 for bookings" with `sip_dtmf_received`.
- Only transfer during opening hours; take a message otherwise.
- Send the person a text with the caller's name and reason before the transfer.
