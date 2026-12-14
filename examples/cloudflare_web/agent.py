"""The voice agent. A plain LiveKit Agents AgentSession; nothing here knows about Cloudflare.

Swap the STT, LLM and TTS for any LiveKit Agents plugin. OpenAI is used so the example needs
one key only.
"""

from __future__ import annotations

from livekit.agents import Agent, AgentSession
from livekit.plugins import openai, silero

INSTRUCTIONS = (
    "You are a friendly voice assistant in a short demo. The caller is talking to you through "
    "Cloudflare's Realtime SFU, not a LiveKit server. Keep every answer to one or two short "
    "sentences, with no lists or formatting, because your words are spoken aloud."
)

GREETING = "Greet the caller in one short sentence and ask how you can help."

_vad: silero.VAD | None = None


def prewarm() -> None:
    """Load the VAD model once per process, before the first call."""
    global _vad
    if _vad is None:
        _vad = silero.VAD.load()


def build_session() -> tuple[AgentSession, Agent]:
    prewarm()
    session = AgentSession(
        vad=_vad,
        stt=openai.STT(model="gpt-4o-mini-transcribe"),
        llm=openai.LLM(model="gpt-4.1-mini"),
        tts=openai.TTS(model="gpt-4o-mini-tts", voice="ash"),
    )
    return session, Agent(instructions=INSTRUCTIONS)
