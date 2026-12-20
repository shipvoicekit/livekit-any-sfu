# Troubleshooting

**`PUBLIC_URL is not set`**
Cloudflare has to reach the server over https. Set `PUBLIC_URL`, or install cloudflared and a
quick tunnel starts for you.

**`missing CF_APP_ID, CF_APP_SECRET`**
Create a Serverless SFU app in the Cloudflare dashboard (Realtime > Serverless SFU) and set
both.

**The call never connects (Cloudflare)**
A proxy in front of the server has to pass WebSocket upgrades on `/cf-adapter/`.

**The agent goes quiet**
The SFU closed a socket and the call ended. Start a new call.

**Phone calls aren't answered (Cloudflare)**
Run `phone-setup` first; the server answers phone calls only when `CF_SIP_CONFIG_ID` and
`CF_SIP_SIGNING_SECRET` are set. The provider must sign in with `CF_SIP_USERNAME` and
`CF_SIP_PASSWORD` over TLS.

**Twilio says the call failed (Daily)**
Check that the number's voice URL is `<PUBLIC_URL>/daily/twilio/voice/<DAILY_PHONE_TOKEN>`
with HTTP POST, and that `PUBLIC_URL` is the server's current URL. A quick tunnel's URL
changes on every start.

**`dial` is refused**
Set `TWILIO_ACCOUNT_SID`, `TWILIO_PHONE_NUMBER` and `TWILIO_AUTH_TOKEN` (or `TWILIO_API_KEY`
and `TWILIO_API_SECRET`), and check that the number matches `DAILY_PHONE_ALLOW`.

**The Daily agent exits after two hours**
The room expired. Raise `DAILY_ROOM_TTL` or set `DAILY_ROOM_URL`.

**A transfer or hang-up does nothing (Cloudflare)**
Cloudflare SIP dial-in is inbound only for now. See [Phone calls](phone-calls.md).

Still stuck? Ask in
[Discussions](https://github.com/shipvoicekit/livekit-any-sfu/discussions) or open an issue.
