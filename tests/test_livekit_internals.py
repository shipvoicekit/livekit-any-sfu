"""livekit_any_sfu.runner relies on LiveKit Agents internals that its public API doesn't
promise. If one of these fails after a livekit-agents upgrade, revisit runner.py before
loosening the pin in pyproject.toml."""

import inspect
from importlib.metadata import version

from livekit.agents import AgentServer, AgentSession, JobContext, get_job_context
from livekit.agents.ipc import job_proc_lazy_main
from livekit.agents.worker import JobExecutorType

from livekit_any_sfu import runner


def test_pinned_version():
    assert version("livekit-agents") == "1.9.2"


def test_server_runs_without_livekit_and_simulates_jobs():
    run = inspect.signature(AgentServer.run).parameters
    assert {"devmode", "unregistered"} <= run.keys()
    sim = inspect.signature(AgentServer.simulate_job).parameters
    assert {"room", "fake_job", "agent_identity"} <= sim.keys()
    # the job's room name is the call id; a fake job gets a mock room instead of a real one
    src = inspect.getsource(AgentServer.simulate_job)
    assert "models.Room(sid=" in src and "name=room" in src
    assert "create_mock_room" in inspect.getsource(job_proc_lazy_main)


def test_thread_executor_is_settable():
    assert JobExecutorType.THREAD
    assert "_job_executor_type" in inspect.getsource(AgentServer.__init__)
    assert "self._job_executor_type" in inspect.getsource(AgentServer.run)
    assert "self._num_idle_processes" in inspect.getsource(AgentServer.run)


def test_job_context_api():
    assert callable(JobContext.is_fake_job)
    assert callable(JobContext.add_shutdown_callback)
    assert callable(JobContext.shutdown)
    assert "required" in inspect.signature(get_job_context).parameters


def test_session_start_keeps_preset_audio_without_a_room():
    runner.install_session_hook()
    original = runner._original_start
    params = inspect.signature(original).parameters
    assert {"agent", "room", "room_options", "record"} <= params.keys()
    assert set(runner._ROOM_KWARGS) <= params.keys()
    # with no room, start() must use session.input.audio / output.audio as set
    src = inspect.getsource(original)
    assert "elif is_given(room)" in src


def test_hook_is_installed_once():
    runner.install_session_hook()
    first = AgentSession.start
    runner.install_session_hook()
    assert AgentSession.start is first
    assert first.__wrapped__ is runner._original_start
