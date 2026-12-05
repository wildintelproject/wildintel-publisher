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
    """git must fail, not wait for a user name or password typed in a terminal nobody may be looking at. Credential
    helpers still work."""
    return {**os.environ, "GIT_TERMINAL_PROMPT": "0"}


class GitCli(GitRepositories):
    def clone(self, url: str, destination: Path, *, timeout: int = DEFAULT_TIMEOUT) -> None:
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


def checkout_matching_tag(repo_dir: Path, version: str, *, timeout: int = DEFAULT_TIMEOUT) -> Optional[str]:
    """Best-effort: tries `version` then `v{version}` (the two conventions a
    bare semver field like CITATION.cff's own commonly maps to as a git
    tag) — for whichever one exists on the remote, shallow-fetches just
    that tag and checks it out. Never raises: if neither candidate exists,
    `repo_dir` is left exactly as it was (whatever `clone_repository` left
    checked out — the default branch's HEAD).

    A `--depth 1` fetch of a tag unrelated to whatever's already shallowly
    cloned is a normal, well-supported git operation — the tag's own
    commit/tree objects don't need to share history with what's already
    present for `git checkout` to switch to it.

    Returns:
        The tag name actually checked out, or None if neither candidate
        exists on the remote.
    """
    for candidate in (version, f"v{version}"):
        try:
            subprocess.run(
                ["git", "fetch", "--depth", "1", "origin", f"refs/tags/{candidate}:refs/tags/{candidate}"],
                cwd=repo_dir, check=True, capture_output=True, text=True, timeout=timeout, env=_environment(),
            )
        except (OSError, subprocess.SubprocessError):
            continue
        subprocess.run(["git", "checkout", candidate], cwd=repo_dir, check=True, capture_output=True, text=True, timeout=timeout)
        return candidate
    return None
