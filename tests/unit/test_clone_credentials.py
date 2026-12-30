"""The token of a clone address is never shown or kept."""
import subprocess

import pytest

from wildintel_publisher.modules.sources.application.software import SoftwareSourceUseCases
from wildintel_publisher.modules.sources.infrastructure.git_source import GitCli
from wildintel_publisher.shared.errors import SourceError

URL = "https://user:SECRET@127.0.0.1:1/r.git"


def test_the_error_of_a_clone_has_no_token(tmp_path):
    with pytest.raises(SourceError) as raised:
        GitCli().clone(URL, tmp_path / "clone")

    assert "SECRET" not in str(raised.value) and "127.0.0.1" in str(raised.value)
    assert raised.value.__cause__ is None and raised.value.__suppress_context__


def test_git_config_keeps_no_token(tmp_path, monkeypatch):
    commands = []
    monkeypatch.setattr(subprocess, "run", lambda command, **kwargs: commands.append(command))

    GitCli().clone(URL, tmp_path / "clone")

    assert commands[-1] == ["git", "remote", "set-url", "origin", "https://127.0.0.1:1/r.git"]


def test_the_session_keeps_no_token(tmp_path):
    class Tasks:
        def new_task(self):
            return "1", tmp_path

        def launch(self, task_id, params, output_dir, work, *, record_start):
            self.params = params

    tasks = Tasks()
    SoftwareSourceUseCases(None, None, tasks).start_clone(URL)

    assert tasks.params["url"] == "https://127.0.0.1:1/r.git"
