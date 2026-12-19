# Call-me-back reminder bot

**Transport:** Daily + your Twilio number. **Difficulty:** Intermediate.

## The problem

Someone asks to be called back at a time. At that time the agent calls them, reminds them of what they asked about, and offers to connect them to a person.

## Parts of the package it uses

`python agent.py dial +1...` or `POST /daily/twilio/dial/<token>` with `metadata`, read back in the job as `ctx.job.metadata`; LiveKit's `create_sip_participant` and `transfer_sip_participant`; `DAILY_PHONE_ALLOW`.

## What "done" looks like

A scheduled call rings your phone at the set time, the agent knows why it's calling, and a no-answer is recorded and retried once.

A full page with a diagram is on the way. Want to take this one now? Open an issue and say so.
