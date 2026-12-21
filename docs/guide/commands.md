# Commands

Your agent file takes these commands once its last line calls a transport's `run_app`.
`python agent.py --help` prints them, with the environment variables they read.

## Cloudflare

```
python agent.py [start | dev | phone-setup [--rotate]]
```

| Command | What it does |
| --- | --- |
| `python agent.py`, `start` or `dev` | serve browser calls, and phone calls once `phone-setup` has run |
| `python agent.py phone-setup` | create (or reuse) a Cloudflare SIP dial-in address, save its settings to `.env` and print the SIP URI |
| `python agent.py phone-setup --rotate` | make a new SIP password; the old one stops working |
| `CF_TRANSPORT=webrtc python agent.py` | serve with the agent as a WebRTC peer (needs the `webrtc` extra) |

## Daily

```
python agent.py [start | dev | phone-setup | dial +1...] [--keep-room]
```

| Command | What it does |
| --- | --- |
| `python agent.py`, `start` or `dev` | create a private room, join it as the agent and print a link; with `DAILY_PHONE_TOKEN` set, also answer phone calls |
| `python agent.py phone-setup` | save `DAILY_PHONE_TOKEN` to `.env` and print the Twilio voice URL |
| `python agent.py dial +15551234567` | ask the running agent to call this number |
| `dial ... --metadata '{...}'` | set the job's metadata (default `{"phone_number": ...}`) |
| `--keep-room` | don't delete the created room on exit |

## Both

| Command | What it does |
| --- | --- |
| `python agent.py --help` | list the commands and environment variables |
| Ctrl-C or SIGTERM | stop taking calls, wait for live ones (up to `DRAIN_TIMEOUT`), delete rooms the server created, stop the agent server |
| a second Ctrl-C or SIGTERM | end live calls now and stop |
