"""A fetch holds the claim on its session while it goes, and one that cannot start is not left as going."""
import asyncio

import pytest

from wildintel_publisher.modules.sessions.application.use_cases import SessionsUseCases
from wildintel_publisher.modules.sessions.infrastructure.session_files import SessionFiles
from wildintel_publisher.modules.sources.application.tasks import BackgroundFetches
from wildintel_publisher.shared.errors import AlreadyRunning


def fetches_in(root) -> tuple[BackgroundFetches, SessionsUseCases]:
    sessions = SessionsUseCases(SessionFiles(lambda: root))
    return BackgroundFetches(sessions, {}, product_type="software", source_type="git"), sessions


def test_the_session_is_claimed_until_the_fetch_ends(tmp_path):
    fetches, sessions = fetches_in(tmp_path)
    # Another instance of the app: its own statuses, the same folder.
    other, _ = fetches_in(tmp_path)
    task_id, output_dir = fetches.new_task()

    async def run():
        fetches.launch(task_id, {}, output_dir, lambda: output_dir, record_start=True)
        with pytest.raises(AlreadyRunning):
            other.launch(task_id, {}, output_dir, lambda: output_dir, record_start=False)
        assert other.status(task_id) is None
        await asyncio.gather(*fetches._running)

    asyncio.run(run())

    assert fetches.status(task_id)["status"] == "done"
    sessions.claim(task_id)()


def test_a_fetch_that_cannot_start_is_not_left_as_going(tmp_path):
    fetches, sessions = fetches_in(tmp_path)
    task_id, output_dir = fetches.new_task()

    # No event loop is running, so there is nowhere to start it.
    with pytest.raises(RuntimeError):
        fetches.launch(task_id, {}, output_dir, lambda: output_dir, record_start=True)

    assert fetches.status(task_id) is None
    sessions.claim(task_id)()
