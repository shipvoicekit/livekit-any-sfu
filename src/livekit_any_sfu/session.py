"""Run an ``AgentSession`` over any SFU transport.

A transport is anything with a ``PcmAudioInput``, a ``PcmAudioOutput``, a ``CallStats``
and a ``closed`` event. ``run_agent`` wires it into the session the way RoomIO would, feeds
LiveKit's per-turn metrics into the stats, and tears down when either side ends.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from typing import Any, Protocol

from livekit.agents import Agent, AgentSession

from .audio import PcmAudioInput, PcmAudioOutput
from .stats import CallStats

logger = logging.getLogger("livekit_any_sfu.session")


class Transport(Protocol):
    audio_input: PcmAudioInput
    audio_output: PcmAudioOutput
    stats: CallStats
    closed: asyncio.Event

    async def aclose(self) -> None: ...


def attach(session: AgentSession, transport: Transport) -> None:
    """Point the session's audio at the transport and collect per-turn metrics."""
    session.input.audio = transport.audio_input
    session.output.audio = transport.audio_output

    @session.on("conversation_item_added")
    def _on_item(ev: Any) -> None:
        item = ev.item
        if getattr(item, "type", None) == "message":
            transport.stats.turns.on_message(
                item.role, dict(item.metrics or {}), item.text_content or ""
            )


async def run_agent(
    session: AgentSession,
    agent: Agent,
    transport: Transport,
    *,
    greeting: str | None = None,
    **start_kwargs: Any,
) -> None:
    """Start the session on the transport and return when the call ends."""
    attach(session, transport)
    transport.audio_input.start()
    transport.audio_output.start()
    start_kwargs.setdefault("record", False)
    try:
        await session.start(agent, **start_kwargs)
        if greeting:
            session.generate_reply(instructions=greeting)
        closed = asyncio.create_task(transport.closed.wait())
        session_closed = asyncio.Event()
        session.on("close", lambda _ev: session_closed.set())
        ended = asyncio.create_task(session_closed.wait())
        await asyncio.wait([closed, ended], return_when=asyncio.FIRST_COMPLETED)
        closed.cancel()
        ended.cancel()
    finally:
        with contextlib.suppress(Exception):
            await session.aclose()
        await transport.aclose()
