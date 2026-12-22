"""git, run as a command: cloning the source of a "software" product and moving a clone to a version's tag."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Optional

from wildintel_publisher.modules.sources.domain.naming import DEFAULT_TIMEOUT
from wildintel_publisher.modules.sources.domain.ports import GitRepositories
from wildintel_publisher.shared.errors import SourceError



def _environment() -> dict[str, str]:
    """The environment git runs with: it fails instead of waiting for a user or password in a terminal.

    Returns:
        A copy of the environment; credential helpers still work.
    """
    return {**os.environ, "GIT_TERMINAL_PROMPT": "0"}


class GitCli(GitRepositories):
    """``GitRepositories`` running the ``git`` command."""
    def clone(self, url: str, destination: Path, *, timeout: int = DEFAULT_TIMEOUT) -> None:
        """See ``GitRepositories.clone``.

        What a failed clone left is removed.

        Args:
            url: The repository.
            destination: The folder to make.
            timeout: Seconds to wait.
        """
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            subprocess.run(
                ["git", "clone", "--depth", "1", url, str(destination)],
                check=True, capture_output=True, text=True, timeout=timeout, env=_environment(),
            )
        except FileNotFoundError as exc:
            raise SourceError("git is not installed or not available on PATH.") from exc
        except subprocess.TimeoutExpired as exc:
            raise SourceError(f"Cloning {url!r} timed out after {timeout}s.") from exc
        except subprocess.CalledProcessError as exc:
            shutil.rmtree(destination, ignore_errors=True)
            raise SourceError(f"git clone failed for {url!r}: {(exc.stderr or '').strip() or exc}") from exc


def _has_local_tag(repo_dir: Path, tag: str, timeout: int) -> bool:
    """Whether the repository already has a tag.

    Args:
        repo_dir: The repository.
        tag: The name of the tag.
        timeout: Seconds to wait.

    Returns:
        True if it has it.
    """
    try:
        subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", f"refs/tags/{tag}"],
            cwd=repo_dir, check=True, capture_output=True, timeout=timeout, env=_environment(),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def checkout_matching_tag(repo_dir: Path, version: str, *, timeout: int = DEFAULT_TIMEOUT) -> Optional[str]:
    """Moves a shallow clone to the tag of a version, if the remote or the repository itself has one.

    It tries ``version`` and then ``v<version>``, the two usual names of the tag of a version. Only that tag is fetched. With
    neither, the clone is left as it was.

    Args:
        repo_dir: The clone.
        version: The version.
        timeout: Seconds to wait for each command.

    Returns:
        The tag checked out, or None if there is neither.

    Raises:
        SourceError: the tag was fetched but can't be checked out.
    """
    for candidate in (version, f"v{version}"):
        try:
            subprocess.run(
                ["git", "fetch", "--depth", "1", "origin", f"refs/tags/{candidate}:refs/tags/{candidate}"],
                cwd=repo_dir, check=True, capture_output=True, text=True, timeout=timeout, env=_environment(),
            )
        except (OSError, subprocess.SubprocessError):
            # Not on the remote (or no remote): a repository that was given as a folder may have the tag itself.
            if not _has_local_tag(repo_dir, candidate, timeout):
                continue
        try:
            subprocess.run(
                ["git", "checkout", candidate],
                cwd=repo_dir, check=True, capture_output=True, text=True, timeout=timeout, env=_environment(),
            )
        except subprocess.TimeoutExpired as exc:
            raise SourceError(f"Checking out tag {candidate!r} timed out after {timeout}s.") from exc
        except subprocess.CalledProcessError as exc:
            raise SourceError(f"git checkout failed for tag {candidate!r}: {(exc.stderr or '').strip() or exc}") from exc
        return candidate
    return None
