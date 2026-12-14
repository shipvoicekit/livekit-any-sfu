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

from livekit.agents import AgentServer, AgentSession, JobContext, get_job_context
from livekit.agents.worker import JobExecutorType, ServerEnvOption

from .session import Transport, attach

logger = logging.getLogger("livekit_any_sfu")

# kwargs of AgentSession.start that only make sense with a LiveKit room
_ROOM_KWARGS = ("room", "room_options", "room_input_options", "room_output_options")


@dataclass
class _Call:
    transport: Transport
    loop: asyncio.AbstractEventLoop  # the loop that owns the transport
    started: asyncio.Event = field(default_factory=asyncio.Event)
    ended: asyncio.Event = field(default_factory=asyncio.Event)
    job: JobContext | None = None
    job_loop: asyncio.AbstractEventLoop | None = None


_calls: dict[str, _Call] = {}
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

    async def run_call(self, name: str, transport: Transport) -> None:
        """Run the entrypoint for one call and return when the call is over.

        ``name`` must be unique among live calls; it becomes the job's room name.
        """
        call = _Call(transport, asyncio.get_running_loop())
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

    def spawn_call(self, name: str, transport: Transport) -> asyncio.Task[None]:
        """``run_call`` as a task the runner keeps track of."""
        task = asyncio.create_task(self.run_call(name, transport))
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
