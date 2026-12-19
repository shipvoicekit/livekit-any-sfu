"""Daily transport.

``run_app(server)`` serves a LiveKit ``AgentServer`` in a Daily room: it creates a private
room, joins it as the agent and prints a link to join. ``serve_room``, ``DailyBot`` and
``DailyTransport`` are the lower-level pieces. Needs ``pip install "livekit-any-sfu[daily]"``.
"""

from .api import DailyError, DailyREST, Room
from .server import run_app, serve_room
from .transport import AGENT_FORMAT, CALLER_FORMAT, DailyBot, DailyTransport

__all__ = [
    "AGENT_FORMAT",
    "CALLER_FORMAT",
    "DailyBot",
    "DailyError",
    "DailyREST",
    "DailyTransport",
    "Room",
    "run_app",
    "serve_room",
]
