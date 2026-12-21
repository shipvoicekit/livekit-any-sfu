# Phone calls on Cloudflare

Phone calls on the Cloudflare transport use Cloudflare's
[SIP dial-in](https://developers.cloudflare.com/realtime/sfu/features/sip/), which is in
beta. Your provider sends the call to a Cloudflare SIP address, the caller becomes a track
on the SFU, and the adapters connect it to your agent like a browser call. With
`CF_TRANSPORT=webrtc` the agent pulls that track over WebRTC instead; setup and the webhook
stay the same. See [Compare](compare.md#phone-calls) for the two side by side.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../assets/diagrams/guide-phone-cloudflare-dark.png">
  <img src="../assets/diagrams/guide-phone-cloudflare.png" alt="Sequence of a Cloudflare phone call: phone-setup once, the phone calls your Twilio number, Twilio dials Cloudflare SIP with a login, Cloudflare sends a signed webhook to your server, the server accepts the call, Cloudflare opens the adapter WebSockets, and the agent talks." width="1000">
</picture>

## Set up

```sh
python agent.py phone-setup
```

It creates (or reuses) a SIP dial-in address, saves its settings to `.env` and prints the
SIP URI. It never prints the secrets; they are only in `.env`:

| Saved to .env | |
| --- | --- |
| `CF_SIP_CONFIG_ID` | the SIP address |
| `CF_SIP_URI`, `CF_SIP_USERNAME` | where the provider sends calls, and its user name |
| `CF_SIP_PASSWORD` | the provider's SIP password |
| `CF_SIP_SIGNING_SECRET` | checks the webhooks Cloudflare sends about each call |
| `CF_SIP_TWIML_TOKEN` | part of the optional Twilio voice URL |

`phone-setup --rotate` makes a new SIP password; the old one stops working.

## Point your number at it

The provider signs in with `CF_SIP_USERNAME` and `CF_SIP_PASSWORD` over TLS. On Twilio, pick
one:

- **A TwiML Bin** on the number (Voice > A call comes in > TwiML Bin). `phone-setup` prints
  it; paste the password from `CF_SIP_PASSWORD`:

  ```xml
  <Response><Dial answerOnBridge="true">
    <Sip username="..." password="...">sip:...;transport=tls</Sip>
  </Dial></Response>
  ```

- **The voice URL** (Webhook, HTTP POST), with a stable `PUBLIC_URL`:
  `<PUBLIC_URL>/sip/twiml/<CF_SIP_TWIML_TOKEN>`. This one also passes the number they called
  as `sip.trunkPhoneNumber`.

Telnyx or another provider: send calls to the SIP URI with the same credentials.

## Run

```sh
python agent.py start
```

On every start the server points the SIP address's webhook at `PUBLIC_URL`, so a quick
tunnel works too. With many servers, `PUBLIC_URL` is the load balancer in front of them all,
and whichever server takes the webhook owns the call; see
[Production](production.md#many-servers-behind-one-address). Each call runs your entrypoint once, with the caller's number in
`sip.phoneNumber`.

## Limits of the beta

- Inbound calls only: no keypad digits, no transfer, no calling out.
- Caller audio is 8 kHz G.711; the transport detects A-law or mu-law (set `CF_SIP_G711_LAW`
  to `alaw` or `ulaw` to fix it).
- An update on Cloudflare's side can drop a live call.

## If it doesn't work

- **Calls aren't answered:** run `phone-setup` first; the server answers phone calls only
  when `CF_SIP_CONFIG_ID` and `CF_SIP_SIGNING_SECRET` are set. The provider must sign in with
  `CF_SIP_USERNAME` and `CF_SIP_PASSWORD` over TLS.
- **A transfer or hang-up does nothing:** Cloudflare SIP dial-in is inbound only for now.
  Use [Phone calls on Daily](phone-daily.md) for those.
