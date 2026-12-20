# A new transport: WHIP, Janus or Vonage

## The problem

The package runs LiveKit agents on Cloudflare and Daily. Teams on other media servers
(a WHIP endpoint, Janus, Vonage Video, mediasoup) want the same thing: keep their media
server, and run an unchanged LiveKit agent on it.

## What "done" looks like

- The LiveKit agent starter runs on your media server with only its last line changed.
- Someone talks to the agent from a browser or the server's own client, and can interrupt it.
- It has tests that run without any keys.
- Your README has a short recording and a voice-to-voice latency number.

## Stretch goals

- Two calls at once.
- Phone calls, if your media server has SIP.
- Propose it upstream with the "New transport" issue form.

How you build it is up to you. Share what you learnt when you add it to
[BUILDS.md](../../BUILDS.md).
