"""A session is taken by one work at a time, also between two instances of the app."""
import subprocess
import sys
import textwrap

import pytest

from wildintel_publisher.modules.sessions.application.use_cases import SessionsUseCases
from wildintel_publisher.modules.sessions.infrastructure.session_files import SessionFiles
from wildintel_publisher.shared.errors import AlreadyRunning


def sessions_in(root) -> SessionsUseCases:
    return SessionsUseCases(SessionFiles(lambda: root))


def a_session(sessions: SessionsUseCases) -> str:
    task_id = sessions.new_task_id()
    sessions.write_manifest(task_id, {"task_id": task_id, "phase": "fetching"})
    return task_id


def test_a_claimed_session_is_neither_claimed_again_nor_discarded(tmp_path):
    first, second = sessions_in(tmp_path), sessions_in(tmp_path)
    task_id = a_session(first)

    release = first.claim(task_id)
    with pytest.raises(AlreadyRunning):
        second.claim(task_id)
    with pytest.raises(AlreadyRunning):
        second.discard_session(task_id)
    assert second.read_manifest(task_id) is not None

    release()
    release()
    second.discard_session(task_id)
    assert second.read_manifest(task_id) is None


def test_another_process_holds_its_claim_until_it_dies(tmp_path):
    sessions = sessions_in(tmp_path)
    task_id = a_session(sessions)
    holder = subprocess.Popen(
        [sys.executable, "-c", textwrap.dedent("""
            import sys, time
            from pathlib import Path
            from wildintel_publisher.modules.sessions.infrastructure.session_files import SessionFiles

            unlock = SessionFiles(lambda: Path(sys.argv[1])).lock(sys.argv[2])
            print("locked", flush=True)
            time.sleep(60)
        """), str(tmp_path), task_id],
        stdout=subprocess.PIPE, text=True,
    )
    try:
        assert holder.stdout.readline().strip() == "locked"
        with pytest.raises(AlreadyRunning):
            sessions.claim(task_id)
    finally:
        holder.kill()
        holder.wait()
        holder.stdout.close()

    sessions.claim(task_id)()


def test_the_locks_are_not_taken_for_sessions(tmp_path):
    sessions = sessions_in(tmp_path)
    task_id = a_session(sessions)
    sessions.claim(task_id)()

    assert SessionFiles(lambda: tmp_path).ids() == [task_id]


def test_what_is_not_a_session_has_nothing_to_claim(tmp_path):
    sessions = sessions_in(tmp_path)

    sessions.claim("../elsewhere")()
    sessions.discard_session("../elsewhere")

    assert list(tmp_path.iterdir()) == []
