# Sales call agent that sends what the caller asks for

## The problem

A sales call goes better when the agent can do things during it, not just talk. The caller
asks for the price list, and it should arrive while they are still on the line. They say "call
me tomorrow" or "call me on the 20th at the same time", and the agent should book that call
back and make it.

## What "done" looks like

- The agent pitches one real (or made-up) company's services in a natural way.
- When the caller asks for the price list or a document, it is sent to them by text or email
  during the call, and the agent says so.
- "Call me tomorrow" or "call me on the 20th at 3" books a callback at that time, and the call
  happens.
- The agent doesn't talk over the caller, and doesn't take background noise or silence for
  speech.
- You measure how long the agent takes to answer after the caller stops talking, and write the
  number in your README.
- Your README shows how to run it and has a short recording.

## Stretch goals

- The caller can say "not interested" and is never called again.
- A short summary of each call, with what was sent and any callback booked.

How you build it is up to you. Share what you learnt when you add it to
[BUILDS.md](../../BUILDS.md).
