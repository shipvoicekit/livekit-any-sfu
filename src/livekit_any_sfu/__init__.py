"""Run LiveKit Agents on SFUs other than LiveKit's.

The core is SFU-agnostic: ``PcmAudioInput`` / ``PcmAudioOutput`` fill an ``AgentSession``'s
audio slots the way RoomIO does, and a connector moves PCM between them and its SFU.
"""

from .audio import PcmAudioInput, PcmAudioOutput, PcmFormat
from .session import Transport, attach, run_agent
from .stats import CallStats

__all__ = [
    "CallStats",
    "PcmAudioInput",
    "PcmAudioOutput",
    "PcmFormat",
    "Transport",
    "attach",
    "run_agent",
]

__version__ = "0.1.0"
