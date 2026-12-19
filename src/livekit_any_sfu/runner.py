"""Run an unchanged LiveKit ``AgentServer`` entrypoint once per SFU call.

LiveKit's ``AgentServer`` only starts a job when a LiveKit server dispatches one. Its console
mode shows the other way in: ``server.run(devmode=True, unregistered=True)`` starts the
server without registering anywhere, and ``server.simulate_job(..., fake_job=True)`` runs the
real entrypoint as a job whose room is a stand-in. ``CallRunner`` does that once per call,
naming the job's room after the call.

Inside the job, the entrypoint calls ``session.start(agent=..., room=ctx.room)`` as usual.
``CallRunner`` wraps ``AgentSession.start`` once: when the current job is one of its calls,
the wrapper points the session's audio at that call's transport and starts the session
without a room. Every other call to ``start`` goes to LiveKit's original unchanged.

Each call's job gets a stand-in room of its own (LiveKit's fake jobs would otherwise share
one). A call can bring a caller (``Caller``): before the entrypoint runs, that room's one
remote participant takes its identity, kind and attributes, so ``ctx.wait_for_participant()``
and ``participant.attributes`` read as they do on LiveKit (a phone caller is kind SIP with
``sip.phoneNumber``). The room's events work too: ``CallRunner.send_dtmf`` makes it emit
``sip_dtmf_received``.

Jobs run on LiveKit's thread executor, each with its own event loop, so the transport's
audio classes hand PCM across loops (see ``PcmAudioInput`` / ``PcmAudioOutput``).

These are LiveKit internals; ``tests/test_livekit_internals.py`` fails if they change.
"""

from __future__ import annotations

import asyncio
import contextlib
import functools
import logging
from dataclasses import dataclass, field
from typing import Any

from livekit import rtc
from livekit.agents import AgentServer, AgentSession, JobContext, get_job_context
from livekit.agents.ipc.mock_room import create_mock_room
from livekit.agents.worker import JobExecutorType, ServerEnvOption

from .session import Transport, attach

logger = logging.getLogger("livekit_any_sfu")

# kwargs of AgentSession.start that only make sense with a LiveKit room
_ROOM_KWARGS = ("room", "room_options", "room_input_options", "room_output_options")


@dataclass
class Caller:
    """Who is on the other end of a call, as the job's remote participant shows it."""

    identity: str
    name: str = ""
    kind: int = rtc.ParticipantKind.PARTICIPANT_KIND_STANDARD
    attributes: dict[str, str] = field(default_factory=dict)


@dataclass
class _Call:
    transport: Transport
    loop: asyncio.AbstractEventLoop  # the loop that owns the transport
    caller: Caller | None = None
    started: asyncio.Event = field(default_factory=asyncio.Event)
    ended: asyncio.Event = field(default_factory=asyncio.Event)
    job: JobContext | None = None
    job_loop: asyncio.AbstractEventLoop | None = None


_calls: dict[str, _Call] = {}

# RFC 4733 event codes, as LiveKit SIP reports them in ``SipDTMF.code``
DTMF_CODES = {
    **{str(i): i for i in range(10)},
    "*": 10,
    "#": 11,
    "A": 12,
    "B": 13,
    "C": 14,
    "D": 15,
}
_original_start: Any = None


def install_session_hook() -> None:
    """Wrap ``AgentSession.start`` once so jobs run by a ``CallRunner`` use their call."""
    global _original_start
    if _original_start is not None:
        return
    _original_start = original = AgentSession.start

    @functools.wraps(original)
    async def start(self: AgentSession, *args: Any, **kwargs: Any) -> Any:
        ctx = get_job_context(required=False)
        call = _calls.get(ctx.job.room.name) if ctx is not None and ctx.is_fake_job() else None
        if call is None:
            return await original(self, *args, **kwargs)
        for key in _ROOM_KWARGS:
            kwargs.pop(key, None)
        kwargs.setdefault("record", False)
        _bind(call, ctx, self)
        return await original(self, *args, **kwargs)

    AgentSession.start = start  # type: ignore[method-assign]


def _own_room(name: str, caller: Caller | None) -> Any:
    """A stand-in room for one job.

    LiveKit gives every fake job the same cached mock room, so calls running side by side
    would share one remote participant and one (mocked) event emitter. Each call gets a
    fresh mock instead, with a working emitter (``on``, ``once``, ``off``, ``emit``) and,
    when there is one, the caller as its remote participant.
    """
    room = create_mock_room.__wrapped__()
    emitter: rtc.EventEmitter[str] = rtc.EventEmitter()
    room.on, room.once, room.off, room.emit = emitter.on, emitter.once, emitter.off, emitter.emit
    room.name = name
    if caller is not None:
        for p in room.remote_participants.values():
            p.identity = caller.identity
            p.name = caller.name
            p.kind = caller.kind
            p.attributes = dict(caller.attributes)
            p.metadata = ""
    return room


def wrap_entrypoint(server: AgentServer) -> None:
    """Wrap ``server``'s entrypoint once so a call's caller is in the room before it runs."""
    entry = server._entrypoint_fnc
    if entry is None or getattr(entry, "_any_sfu_wrapped", False):
        return

    @functools.wraps(entry)
    async def entrypoint(ctx: JobContext) -> None:
        call = _calls.get(ctx.job.room.name) if ctx.is_fake_job() else None
        if call is not None:
            ctx._room = _own_room(ctx.job.room.name, call.caller)
        if call is not None and call.caller is not None:
            logger.info(
                "job %s: caller %s, attributes %s",
                ctx.job.room.name,
                call.caller.identity,
                sorted(call.caller.attributes),
            )
        await entry(ctx)

    entrypoint._any_sfu_wrapped = True  # type: ignore[attr-defined]
    server._entrypoint_fnc = entrypoint


def _bind(call: _Call, ctx: JobContext, session: AgentSession) -> None:
    """On the job's loop: give the session the call's audio and tie their lifetimes."""
    t = call.transport
    call.job = ctx
    call.job_loop = asyncio.get_running_loop()
    attach(session, t)
    t.audio_input.start()
    t.audio_output.start()

    async def _on_job_shutdown(*_: Any) -> None:
        # stop the agent audio on this loop, then let the transport's loop finish the call
        with contextlib.suppress(Exception):
            await t.audio_output.aclose()
        call.loop.call_soon_threadsafe(call.ended.set)

    ctx.add_shutdown_callback(_on_job_shutdown)
    session.on("close", lambda _ev: ctx.shutdown("agent session closed"))
    call.loop.call_soon_threadsafe(call.started.set)


class CallRunner:
    """Runs ``server``'s entrypoint for each call handed to ``run_call``."""

    def __init__(self, server: AgentServer) -> None:
        self.server = server
        self._task: asyncio.Task[None] | None = None
        self._calls: set[asyncio.Task[None]] = set()

    async def start(self) -> None:
        """Start ``server`` without a LiveKit server. Returns once it accepts jobs."""
        install_session_hook()
        wrap_entrypoint(self.server)
        # one event loop per job, in this process: the job reaches the call's sockets
        self.server._job_executor_type = JobExecutorType.THREAD
        # devmode keeps no warm job; keep one so a call doesn't wait for setup_fnc (VAD load)
        if isinstance(self.server._num_idle_processes, ServerEnvOption):
            self.server._num_idle_processes = 1
        ready = asyncio.Event()
        self.server.once("worker_started", lambda *_: ready.set())
        self._task = asyncio.create_task(self.server.run(devmode=True, unregistered=True))
        done, _ = await asyncio.wait(
            [asyncio.create_task(ready.wait()), self._task], return_when=asyncio.FIRST_COMPLETED
        )
        if self._task in done:
            self._task.result()  # raises the server's startup error
            raise RuntimeError("agent server stopped while starting")

    async def run_call(
        self, name: str, transport: Transport, *, caller: Caller | None = None
    ) -> None:
        """Run the entrypoint for one call and return when the call is over.

        ``name`` must be unique among live calls; it becomes the job's room name. ``caller``
        sets who the job's remote participant is.
        """
        call = _Call(transport, asyncio.get_running_loop(), caller)
        _calls[name] = call
        try:
            await self.server.simulate_job(name, fake_job=True, agent_identity=f"agent-{name}")
            ended = asyncio.create_task(call.ended.wait())
            closed = asyncio.create_task(transport.closed.wait())
            await asyncio.wait([ended, closed], return_when=asyncio.FIRST_COMPLETED)
            closed.cancel()
            if not call.ended.is_set() and call.job is not None and call.job_loop is not None:
                # the caller left: end the job the way LiveKit ends one, then wait for it
                with contextlib.suppress(RuntimeError):
                    call.job_loop.call_soon_threadsafe(call.job.shutdown, "call ended")
                with contextlib.suppress(asyncio.TimeoutError):
                    await asyncio.wait_for(asyncio.shield(ended), 10)
            ended.cancel()
        finally:
            _calls.pop(name, None)
            await transport.aclose()

    def send_dtmf(self, name: str, digit: str) -> bool:
        """Hand a keypad digit the caller pressed to call ``name``'s job.

        The job's room emits ``sip_dtmf_received`` with an ``rtc.SipDTMF``, as it does for a
        LiveKit SIP caller, so ``ctx.room.on("sip_dtmf_received", ...)`` works unchanged.
        Returns False when the call or its job isn't running.
        """
        call = _calls.get(name)
        code = DTMF_CODES.get(digit)
        if call is None or call.job is None or call.job_loop is None or code is None:
            return False
        job = call.job

        def emit() -> None:
            caller = next(iter(job.room.remote_participants.values()), None)
            job.room.emit(
                "sip_dtmf_received", rtc.SipDTMF(code=code, digit=digit, participant=caller)
            )

        try:
            call.job_loop.call_soon_threadsafe(emit)
        except RuntimeError:  # the job's loop is closed
            return False
        return True

    def spawn_call(
        self, name: str, transport: Transport, *, caller: Caller | None = None
    ) -> asyncio.Task[None]:
        """``run_call`` as a task the runner keeps track of."""
        task = asyncio.create_task(self.run_call(name, transport, caller=caller))
        self._calls.add(task)
        task.add_done_callback(self._calls.discard)
        return task

    async def aclose(self) -> None:
        for task in list(self._calls):
            task.cancel()
        if self._calls:
            await asyncio.wait(self._calls, timeout=10)
        with contextlib.suppress(Exception):
            await self.server.aclose()
        if self._task is not None:
            with contextlib.suppress(Exception, asyncio.CancelledError):
                await asyncio.wait_for(self._task, 10)
