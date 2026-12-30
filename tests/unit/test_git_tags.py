"""The tag of a version, with real repositories."""
import subprocess
from pathlib import Path

import pytest

from wildintel_publisher.modules.sources.infrastructure.git_source import GitCli, checkout_matching_tag
from wildintel_publisher.shared.errors import SourceError


def _git(folder: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false",
         "-c", "tag.gpgsign=false", *args], check=True, capture_output=True, text=True,
    ).stdout.strip()


def _commit(folder: Path, content: str) -> None:
    (folder / "main.py").write_text(content, encoding="utf-8")
    _git(folder, "add", "main.py")
    _git(folder, "commit", "-qm", content)


@pytest.fixture
def origin(tmp_path) -> Path:
    """A repository whose tag v1.0 is one commit behind its tip."""
    folder = tmp_path / "origin"
    folder.mkdir()
    _git(folder, "init", "-q", "-b", "main")
    _commit(folder, "released")
    _git(folder, "tag", "v1.0")
    _commit(folder, "later")
    return folder


def test_a_clone_holds_the_tags_behind_its_tip(origin, tmp_path):
    GitCli().clone(origin.as_uri(), tmp_path / "clone")

    assert _git(tmp_path / "clone", "tag", "--list") == "v1.0"


def test_the_tag_wins_over_a_branch_of_the_same_name(origin):
    _git(origin, "branch", "v1.0", "main")

    assert checkout_matching_tag(origin, "1.0") == "v1.0"
    assert (origin / "main.py").read_text(encoding="utf-8") == "released"


def test_a_tag_that_is_nowhere_is_none(origin, tmp_path):
    GitCli().clone(origin.as_uri(), tmp_path / "clone")

    assert checkout_matching_tag(tmp_path / "clone", "9.9") is None


def test_a_remote_that_cannot_be_asked_is_not_a_missing_tag(origin, tmp_path):
    GitCli().clone(origin.as_uri(), tmp_path / "clone")
    _git(tmp_path / "clone", "remote", "set-url", "origin", (tmp_path / "gone").as_uri())

    with pytest.raises(SourceError, match="could not be asked"):
        checkout_matching_tag(tmp_path / "clone", "9.9")
    assert checkout_matching_tag(tmp_path / "clone", "1.0") == "v1.0"  # the tag it already has needs no remote


def test_a_clone_that_times_out_leaves_nothing(tmp_path, monkeypatch):
    def slow(command, **kwargs):
        (tmp_path / "clone").mkdir()
        raise subprocess.TimeoutExpired(command, 1)

    monkeypatch.setattr(subprocess, "run", slow)

    with pytest.raises(SourceError, match="timed out"):
        GitCli().clone("https://example.org/r.git", tmp_path / "clone", timeout=1)
    assert not (tmp_path / "clone").exists()


def test_a_tag_already_there_asks_the_remote_nothing(origin, tmp_path, monkeypatch):
    GitCli().clone(origin.as_uri(), tmp_path / "clone")
    run, commands = subprocess.run, []
    monkeypatch.setattr(subprocess, "run", lambda command, **kwargs: commands.append(command[1]) or run(command, **kwargs))

    assert checkout_matching_tag(tmp_path / "clone", "1.0") == "v1.0"
    # "1.0" is not there and is asked for; "v1.0" is, and is not.
    assert commands.count("fetch") == 1
