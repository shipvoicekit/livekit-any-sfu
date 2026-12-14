import logging

from dotenv import load_dotenv
from livekit.agents import Agent, AgentSession
from livekit.plugins import openai, silero

from livekit_any_sfu import cloudflare

logger = logging.getLogger("agent")

load_dotenv()  # CF_APP_ID, CF_APP_SECRET, OPENAI_API_KEY (and PUBLIC_URL, optional)


class Assistant(Agent):
    def __init__(self) -> None:
        super().__init__(
            instructions=(
                "You are a friendly voice assistant. Keep every answer to one or two short "
                "sentences, with no lists or formatting, because your words are spoken aloud."
            ),
        )


def prewarm(proc: cloudflare.JobProcess) -> None:
    # load the VAD model once per process, not once per call
    proc.userdata["vad"] = silero.VAD.load()


server = cloudflare.AgentServer(setup_fnc=prewarm)


@server.rtc_session()
async def my_agent(ctx: cloudflare.JobContext):
    session = AgentSession(
        stt=openai.STT(model="gpt-4o-mini-transcribe"),
        llm=openai.LLM(model="gpt-4.1-mini"),
        tts=openai.TTS(model="gpt-4o-mini-tts", voice="ash"),
        vad=ctx.proc.userdata["vad"],
    )

    # in place of session.start(agent=..., room=ctx.room): the caller is on Cloudflare
    await ctx.start(session, agent=Assistant())

    await session.generate_reply(instructions="Greet the user and offer your help.")


if __name__ == "__main__":
    cloudflare.run_app(server)
