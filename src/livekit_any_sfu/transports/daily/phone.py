"""Phone calls on the Daily transport: a Twilio number's calls through Daily SIP dial-in.

The number's voice URL points at this server. Per call, before Twilio connects it:

1. create a private Daily room with SIP dial-in on Daily's own SIP provider
2. join it as the agent and wait for ``dialin-ready``: the room's SIP address can take a call
3. answer Twilio with ``<Dial><Sip>`` to that address; the caller joins the room
4. run the entrypoint once, with the caller as a SIP participant (``sip.phoneNumber`` from
   Twilio's From, ``sip.trunkPhoneNumber`` from its To)
5. when the call ends, leave the room and delete it

Each call gets its own room and its own seat for the agent, so calls run side by side.
Keypad digits reach the job as ``sip_dtmf_received`` on ``ctx.room``, as with LiveKit SIP.

    phone -> Twilio number -> voice URL (this server) -> Daily room per call (SIP dial-in)
          -> caller is a participant -> DailyTransport -> AgentSession

Docs: https://docs.daily.co/docs/guides/features/dial-in-dial-out/sip
"""

from __future__ import annotations

import asyncio
import base64
import contextlib
import hashlib
import hmac
import logging
import os
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from aiohttp import web
from livekit import rtc

from ...runner import Caller, CallRunner
from ...serve import update_env_file
from .api import DailyREST
from .transport import DailyBot, DailyTransport

logger = logging.getLogger("livekit_any_sfu.daily.phone")

VOICE_PATH = "/daily/twilio/voice"
READY_TIMEOUT_S = 8.0  # Twilio waits 15 s for a voice URL to answer
NO_SHOW_S = 60.0  # a room nobody dialed into is deleted after this
ROOM_TTL_S = 3600  # the longest phone call

_SORRY = (
    '<?xml version="1.0" encoding="UTF-8"?><Response>'
    "<Say>Sorry, the agent is not available right now.</Say><Hangup/></Response>"
)


@dataclass
class PhoneConfig:
    """``from_env`` reads ``DAILY_PHONE_TOKEN`` (in the voice URL) and, if set,
    ``TWILIO_AUTH_TOKEN`` (to check Twilio's ``X-Twilio-Signature``)."""

    token: str
    twilio_auth_token: str = ""

    @classmethod
    def from_env(cls, environ: Any = None) -> PhoneConfig | None:
        env = os.environ if environ is None else environ
        token = env.get("DAILY_PHONE_TOKEN", "")
        if not token:
            return None
        return cls(token=token, twilio_auth_token=env.get("TWILIO_AUTH_TOKEN", ""))


# -- Twilio ------------------------------------------------------------------------------------


def twilio_signature(url: str, params: dict[str, str], auth_token: str) -> str:
    """Twilio's ``X-Twilio-Signature`` for a form POST: HMAC-SHA1 over the full URL followed
    by each parameter name and value, sorted by name, base64-encoded."""
    data = url + "".join(k + params[k] for k in sorted(params))
    digest = hmac.new(auth_token.encode(), data.encode(), hashlib.sha1).digest()
    return base64.b64encode(digest).decode()


def caller_from_twilio(params: dict[str, str]) -> Caller:
    """The caller as LiveKit SIP shows one: kind SIP, identity ``sip_<number>``, with
    ``sip.phoneNumber``, ``sip.trunkPhoneNumber`` and ``sip.callID`` attributes."""
    number, to, sid = params.get("From", ""), params.get("To", ""), params.get("CallSid", "")
    attrs = {"sip.callStatus": "active"}
    if sid:
        attrs["sip.callID"] = sid
    if number:
        attrs["sip.phoneNumber"] = number
    if to:
        attrs["sip.trunkPhoneNumber"] = to
    who = number or sid[:8] or "unknown"
    return Caller(
        identity=f"sip_{who}",
        name=f"Phone {who}",
        kind=rtc.ParticipantKind.PARTICIPANT_KIND_SIP,
        attributes=attrs,
    )


def dial_twiml(sip_endpoint: str) -> str:
    """TwiML that sends the call to a Daily room's SIP address."""
    uri = sip_endpoint if sip_endpoint.startswith("sip:") else f"sip:{sip_endpoint}"
    return (
        '<?xml version="1.0" encoding="UTF-8"?><Response><Dial answerOnBridge="true">'
        f"<Sip>{escape(uri)}</Sip></Dial></Response>"
    )


# -- the phone line ----------------------------------------------------------------------------


@dataclass
class PhoneCall:
    sid: str
    room: str
    sip_endpoint: str
    bot: DailyBot
    caller: Caller
    started: float
    done: asyncio.Event
    job: asyncio.Task[None] | None = None


class PhoneLine:
    """Answers a Twilio number's calls, each in a new Daily room, and runs the entrypoint."""

    def __init__(
        self,
        *,
        runner: CallRunner,
        rest: DailyREST,
        config: PhoneConfig,
        public_url: str,
        bot_factory: Callable[..., DailyBot] = DailyBot,
        ready_timeout_s: float = READY_TIMEOUT_S,
        no_show_s: float = NO_SHOW_S,
    ) -> None:
        self.runner = runner
        self.rest = rest
        self.config = config
        self.public_url = public_url.rstrip("/")
        self.bot_factory = bot_factory
        self.ready_timeout_s = ready_timeout_s
        self.no_show_s = no_show_s
        self.calls: dict[str, PhoneCall] = {}  # Twilio CallSid -> call
        self._tasks: set[asyncio.Task[None]] = set()

    def routes(self) -> list[web.RouteDef]:
        return [web.post(VOICE_PATH + "/{token}", self.voice)]

    async def voice(self, request: web.Request) -> web.Response:
        """Twilio's voice URL: set up a room for the call and send the call there."""
        if not hmac.compare_digest(request.match_info.get("token", ""), self.config.token):
            raise web.HTTPNotFound()
        params = {k: str(v) for k, v in (await request.post()).items()}
        if self.config.twilio_auth_token:
            url = self.public_url + request.path_qs
            expected = twilio_signature(url, params, self.config.twilio_auth_token)
            got = request.headers.get("X-Twilio-Signature", "")
            if not hmac.compare_digest(expected, got):
                logger.warning("twilio: bad signature, rejected")
                raise web.HTTPForbidden()
        sid = params.get("CallSid", "")
        if not sid:
            raise web.HTTPBadRequest()
        if sid in self.calls:  # Twilio retried; the room is already waiting
            body = dial_twiml(self.calls[sid].sip_endpoint)
            return web.Response(text=body, content_type="text/xml")
        try:
            body = await self.answer(params)
        except Exception:
            logger.exception("phone: could not set up call %s", sid[:12])
            body = _SORRY
        return web.Response(text=body, content_type="text/xml")

    async def answer(self, params: dict[str, str]) -> str:
        """Create the call's room, put the agent in it, and return the TwiML to dial it."""
        t0 = time.monotonic()
        sid = params["CallSid"]
        caller = caller_from_twilio(params)
        room = await self.rest.create_room(ttl_s=ROOM_TTL_S, sip_dial_in=caller.name)
        name = f"phone-{sid[-12:]}"
        call: PhoneCall | None = None
        try:
            token = await self.rest.meeting_token(room.name, user_name="agent", owner=True)
            done = asyncio.Event()

            def on_caller(pid: str, p: dict, transport: DailyTransport) -> None:
                logger.info(
                    "phone %s: caller in the room %.0f ms after Twilio's request",
                    sid[:12],
                    (time.monotonic() - t0) * 1000,
                )
                job = self.runner.spawn_call(name, transport, caller=caller)
                job.add_done_callback(lambda _: done.set())
                if call is not None:
                    call.job = job

            bot = self.bot_factory(room.url, token, on_caller, name="agent")
            bot.on_dtmf = lambda digit: self._dtmf(name, sid, digit)
            call = PhoneCall(sid, room.name, room.sip_endpoint, bot, caller, t0, done)
            self.calls[sid] = call
            await bot.join()
            try:
                await asyncio.wait_for(bot.dialin_ready.wait(), self.ready_timeout_s)
            except asyncio.TimeoutError:
                logger.warning("phone %s: no dial-in ready event; dialing anyway", sid[:12])
        except BaseException:
            await self._end(call, room.name)
            raise
        logger.info(
            "phone %s: room ready for %s in %.0f ms",
            sid[:12],
            caller.attributes.get("sip.phoneNumber", "?"),
            (time.monotonic() - t0) * 1000,
        )
        task = asyncio.create_task(self._watch(call))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return dial_twiml(room.sip_endpoint)

    def _dtmf(self, name: str, sid: str, digit: str) -> None:
        logger.info("phone %s: keypad %s", sid[:12], digit)
        self.runner.send_dtmf(name, digit)

    async def _watch(self, call: PhoneCall) -> None:
        """End the call's room when the job ends, Daily removes the agent, or nobody came."""
        done = asyncio.create_task(call.done.wait())
        gone = asyncio.create_task(call.bot.gone.wait())
        try:
            await asyncio.wait(
                [done, gone], timeout=self.no_show_s, return_when=asyncio.FIRST_COMPLETED
            )
            if call.job is None and not done.done():
                logger.warning("phone %s: the caller never reached the room", call.sid[:12])
            else:
                await asyncio.wait([done, gone], return_when=asyncio.FIRST_COMPLETED)
        finally:
            done.cancel()
            gone.cancel()
            await self._end(call, call.room)

    async def _end(self, call: PhoneCall | None, room: str) -> None:
        if call is not None:
            self.calls.pop(call.sid, None)
            await call.bot.leave()
            if call.job is not None and not call.job.done():
                with contextlib.suppress(asyncio.TimeoutError, Exception):
                    await asyncio.wait_for(asyncio.shield(call.job), 15)
            logger.info(
                "phone %s: over after %.0fs", call.sid[:12], time.monotonic() - call.started
            )
        with contextlib.suppress(Exception):
            await self.rest.delete_room(room)

    async def aclose(self) -> None:
        for call in list(self.calls.values()):
            call.bot.gone.set()  # wakes its watcher, which leaves and deletes the room
        if self._tasks:
            await asyncio.wait(self._tasks, timeout=20)


# -- phone-setup ---------------------------------------------------------------------------


def phone_setup(
    *, env_path: Path, public_url: str = "", environ: Any = None, out: Any = print
) -> dict[str, str]:
    """Save a ``DAILY_PHONE_TOKEN`` to ``env_path`` (unless one is set) and print the Twilio
    voice URL to use. Changes nothing at Daily or Twilio and buys nothing."""
    env = os.environ if environ is None else environ
    saved: dict[str, str] = {}
    if not env.get("DAILY_PHONE_TOKEN"):
        saved["DAILY_PHONE_TOKEN"] = secrets.token_urlsafe(24)
        update_env_file(env_path, saved)
        out(f"Saved DAILY_PHONE_TOKEN to {env_path}.")
    else:
        out("DAILY_PHONE_TOKEN is already set; keeping it.")
    base = public_url.rstrip("/") or "<PUBLIC_URL>"
    out(
        _SETUP_DONE.format(
            url=f"{base}{VOICE_PATH}/<DAILY_PHONE_TOKEN>",
            signed="on" if env.get("TWILIO_AUTH_TOKEN") else "off (set TWILIO_AUTH_TOKEN)",
        )
    )
    return saved


_SETUP_DONE = """
Point your Twilio number at this server. In the Twilio console: Phone Numbers > your
number > Voice > A call comes in > Webhook, HTTP POST:

  {url}

The token is the value of DAILY_PHONE_TOKEN in your .env. With no PUBLIC_URL, the quick
tunnel's URL changes on every start, so use a stable PUBLIC_URL for a real number.
Twilio signature check: {signed}.

Then run the agent as usual (start or dev). Each call gets its own Daily room with SIP
dial-in (Daily SIP minutes apply), and the agent answers it with your entrypoint.
"""
