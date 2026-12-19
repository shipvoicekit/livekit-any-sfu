# Security

## Supported versions

Fixes go into the latest minor release. Please upgrade before reporting.

## Reporting a vulnerability

Please don't open a public issue. Report it privately through
[GitHub's private vulnerability reporting](https://github.com/shipvoicekit/livekit-any-sfu/security/advisories/new).
If you can't use that, email mahimai@shipvoice.dev. Include what's affected, how to
reproduce it, and what an attacker could do. You'll get an answer within a few days.

Things worth reporting: a way around a webhook's token or signature check
(`DAILY_PHONE_TOKEN`, Twilio's `X-Twilio-Signature`, Cloudflare's SIP webhook), a way to place
calls or transfers the allow list should stop, or secrets showing up in logs.

Never put API keys, phone tokens or phone numbers in a report; describe them instead.
