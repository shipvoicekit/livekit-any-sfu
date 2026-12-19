"""``run_app(server)``: serve a LiveKit ``AgentServer`` in a Daily room.

Creates a short-lived private room (or uses ``DAILY_ROOM_URL``), joins it as the bot and
prints a link for a person to join from a browser. Each person who joins runs the
entrypoint once as a LiveKit job, with them as the job's remote participant.

Shutdown, from Ctrl-C or from Daily removing the bot (the room expired), always goes the
same way: end the calls, leave and wait for it, release the client, stop the agent
server, delete the room we made, and only then ``Daily.deinit()``.
"""

from __future__ import annotations

import asyncio
import contextlib
import gc
import json
import logging
import os
import signal
import sys
import time

from livekit.agents import AgentServer

from ...runner import Caller, CallRunner
from .api import DailyREST
from .transport import DailyBot, DailyTransport, sdk

logger = logging.getLogger("livekit_any_sfu.daily")

DEFAULT_ROOM_TTL_S = 2 * 3600


async def serve_room(
    server: AgentServer,
    rest: DailyREST,
    *,
    room_url: str = "",
    keep_room: bool = False,
    room_ttl_s: int = DEFAULT_ROOM_TTL_S,
    stop: asyncio.Event | None = None,
) -> None:
    """Run ``server`` in a Daily room until ``stop`` is set or Daily removes the bot.

    Without ``room_url`` it creates a room, and deletes it on the way out unless
    ``keep_room``. Needs ``Daily.init()`` to have been called (``run_app`` does).
    """
    stop = stop or asyncio.Event()
    room_url = room_url.rstrip("/")
    created = not room_url
    if created:
        room = await rest.create_room(ttl_s=room_ttl_s)
        room_name, room_url = room.name, room.url
    else:
        room_name = room_url.rsplit("/", 1)[-1]
    bot_token = await rest.meeting_token(room_name, user_name="agent", owner=True)
    guest_token = await rest.meeting_token(room_name, user_name="guest")

    runner = CallRunner(server)
    await runner.start()
    calls: set[asyncio.Task[None]] = set()

    def on_caller(pid: str, p: dict, transport: DailyTransport) -> None:
        name = (p.get("info") or {}).get("userName", "")
        started = time.monotonic()

        async def run() -> None:
            await runner.run_call(
                f"daily-{pid[:8]}", transport, caller=Caller(identity=name or pid, name=name)
            )
            logger.info(
                "call with %s over after %.0fs: %s",
                name or pid,
                time.monotonic() - started,
                json.dumps(transport.stats.as_dict()),
            )

        task = asyncio.create_task(run())
        calls.add(task)
        task.add_done_callback(calls.discard)

    bot = DailyBot(room_url, bot_token, on_caller)
    try:
        await bot.join()
        logger.info("agent joined %s", room_url)
        # browsers take the token in the link; daily-python takes it as meeting_token
        print(f"\nJoin the call: {room_url}?t={guest_token}\n", flush=True)
        waits = [asyncio.create_task(stop.wait()), asyncio.create_task(bot.gone.wait())]
        try:
            await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
        finally:
            for w in waits:
                w.cancel()
    finally:
        logger.info("shutting down")
        await bot.leave()
        if calls:
            await asyncio.wait(calls, timeout=15)
        await runner.aclose()
        if created and not keep_room:
            with contextlib.suppress(Exception):
                await rest.delete_room(room_name)
                logger.info("deleted room %s", room_name)
        await rest.aclose()


def run_app(
    server: AgentServer,
    *,
    api_key: str | None = None,
    room_url: str | None = None,
    keep_room: bool | None = None,
    room_ttl_s: int | None = None,
) -> None:
    """Serve ``server``'s entrypoint in a Daily room (blocking).

    Arguments fall back to the environment: ``api_key`` DAILY_API_KEY, ``room_url``
    DAILY_ROOM_URL (empty: create a room), ``room_ttl_s`` DAILY_ROOM_TTL (seconds, default
    7200). ``--keep-room`` keeps a created room on exit.
    """
    args = sys.argv[1:]
    if args and args[0] in ("-h", "--help", "help"):
        print(_HELP.format(prog=os.path.basename(sys.argv[0])))
        return
    daily = sdk()
    api_key = api_key or os.environ.get("DAILY_API_KEY", "")
    room_url = room_url if room_url is not None else os.environ.get("DAILY_ROOM_URL", "")
    keep_room = keep_room if keep_room is not None else "--keep-room" in args
    ttl = room_ttl_s or int(os.environ.get("DAILY_ROOM_TTL", DEFAULT_ROOM_TTL_S))
    if not logging.getLogger().handlers:
        logging.basicConfig(
            level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s"
        )
    rest = DailyREST(api_key)

    async def main() -> None:
        stop = asyncio.Event()
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            with contextlib.suppress(NotImplementedError):  # Windows
                loop.add_signal_handler(sig, stop.set)
        await serve_room(
            server, rest, room_url=room_url, keep_room=keep_room, room_ttl_s=ttl, stop=stop
        )

    daily.Daily.init()
    try:
        asyncio.run(main())
    finally:
        # the bot, its client and its track reference each other; free them while Daily is
        # still initialised, or their native drop runs after deinit and crashes
        gc.collect()
        daily.Daily.deinit()


_HELP = """usage: python {prog} [start | dev] [--keep-room]

Serves your LiveKit Agents entrypoint in a Daily room. Open the printed link in a browser.

  start, dev    create a private room, join it as the agent, print a link to join
  --keep-room   don't delete the room on exit

environment:
  DAILY_API_KEY    Daily API key (dashboard > Developers)
  DAILY_ROOM_URL   use this room instead of creating one (it is never deleted)
  DAILY_ROOM_TTL   lifetime of a created room in seconds (default 7200); when it expires
                   Daily removes the agent and the program exits
"""
