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
from wildintel_publisher.shared.urls import public_url



def _without_credentials(text: str, url: str) -> str:
    """A message of git or about it, with no token.

    Args:
        text: The message.
        url: The address it may quote.

    Returns:
        It, with the address made public.
    """
    return text.replace(url, public_url(url))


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
            # A shallow clone holds no tag but that of its tip: the others are asked for too, which the source checks look at.
            subprocess.run(
                ["git", "fetch", "--depth", "1", "origin", "refs/tags/*:refs/tags/*"],
                cwd=destination, check=True, capture_output=True, text=True, timeout=timeout, env=_environment(),
            )
            if public_url(url) != url:  # git keeps the address in .git/config, token and all
                subprocess.run(
                    ["git", "remote", "set-url", "origin", public_url(url)],
                    cwd=destination, check=True, capture_output=True, text=True, timeout=timeout, env=_environment(),
                )
        except FileNotFoundError as exc:
            raise SourceError("git is not installed or not available on PATH.") from exc
        except subprocess.TimeoutExpired as exc:
            shutil.rmtree(destination, ignore_errors=True)
            raise SourceError(f"Cloning {public_url(url)!r} timed out after {timeout}s.") from None
        except subprocess.CalledProcessError as exc:
            shutil.rmtree(destination, ignore_errors=True)
            said = (exc.stderr or "").strip() or f"git exited with {exc.returncode}"
            raise SourceError(f"git clone failed for {public_url(url)!r}: {_without_credentials(said, url)}") from None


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


def _has_origin(repo_dir: Path, timeout: int) -> bool:
    """Whether the repository has a remote to ask.

    Args:
        repo_dir: The repository.
        timeout: Seconds to wait.

    Returns:
        True if it has ``origin``.
    """
    try:
        subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=repo_dir, check=True, capture_output=True, timeout=timeout, env=_environment(),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def _fetch_tag(repo_dir: Path, tag: str, timeout: int) -> Optional[str]:
    """Asks the remote for a tag.

    Args:
        repo_dir: The repository.
        tag: The name of the tag.
        timeout: Seconds to wait.

    Returns:
        Why the remote could not be asked; None if it gave the tag or said it has none.
    """
    try:
        subprocess.run(
            ["git", "fetch", "--depth", "1", "origin", f"refs/tags/{tag}:refs/tags/{tag}"],
            # In English: what it says is read. An empty GIT_ASKPASS stops git opening a password dialog nobody may answer.
            cwd=repo_dir, check=True, capture_output=True, text=True, timeout=timeout,
            env={**_environment(), "LC_ALL": "C", "GIT_ASKPASS": ""},
        )
    except subprocess.CalledProcessError as exc:
        said = (exc.stderr or "").strip()
        return None if "couldn't find remote ref" in said else said or str(exc)
    except (OSError, subprocess.SubprocessError) as exc:
        return str(exc)
    return None


def uncommitted_changes(repo_dir: Path, *, timeout: int = DEFAULT_TIMEOUT) -> list[str]:
    """The files git follows that are not as in the last commit, staged or not.

    ``metadata.json`` is not one of them: the application writes it.

    Args:
        repo_dir: The repository.
        timeout: Seconds to wait.

    Returns:
        Their paths.

    Raises:
        SourceError: git can't tell.
    """
    try:
        result = subprocess.run(
            ["git", "diff", "--name-only", "-z", "HEAD", "--", ".", ":(exclude)metadata.json"],
            cwd=repo_dir, check=True, capture_output=True, timeout=timeout, env=_environment(),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise SourceError(f"git can't compare {repo_dir} with its last commit.") from exc
    return [os.fsdecode(name) for name in result.stdout.split(b"\0") if name]


def refuse_uncommitted(repo_dir: Path, tag: str, *, timeout: int = DEFAULT_TIMEOUT) -> None:
    """What is published under a tag must be what was committed; nothing is discarded to make it so.

    Args:
        repo_dir: The repository.
        tag: The tag of the version.
        timeout: Seconds to wait.

    Raises:
        SourceError: there are uncommitted changes.
    """
    changed = uncommitted_changes(repo_dir, timeout=timeout)
    if changed:
        shown = ", ".join(changed[:10]) + ("…" if len(changed) > 10 else "")
        raise SourceError(
            f"There are uncommitted changes, which are not part of version {tag!r}: {shown}. Commit them and move the tag, or "
            "stash them, and load the source again.",
        )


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
        SourceError: there is no such tag here and the remote can't be asked, or the tag can't be checked out.
    """
    remote = _has_origin(repo_dir, timeout)
    unanswered = None
    for candidate in (version, f"v{version}"):
        # A clone holds every tag already, and a folder may have it itself: the remote is asked only for one that is not here.
        if not _has_local_tag(repo_dir, candidate, timeout):
            unanswered = unanswered or (_fetch_tag(repo_dir, candidate, timeout) if remote else None)
            if not _has_local_tag(repo_dir, candidate, timeout):
                continue
        refuse_uncommitted(repo_dir, candidate, timeout=timeout)  # before anything is moved
        try:
            # By its full name: a branch may be called the same, and would win.
            subprocess.run(
                ["git", "checkout", "--detach", f"refs/tags/{candidate}"],
                cwd=repo_dir, check=True, capture_output=True, text=True, timeout=timeout, env=_environment(),
            )
        except subprocess.TimeoutExpired as exc:
            raise SourceError(f"Checking out tag {candidate!r} timed out after {timeout}s.") from exc
        except subprocess.CalledProcessError as exc:
            raise SourceError(f"git checkout failed for tag {candidate!r}: {(exc.stderr or '').strip() or exc}") from exc
        return candidate
    if unanswered:
        raise SourceError(f"The remote could not be asked for the tag of version {version!r}: {unanswered}")
    return None
