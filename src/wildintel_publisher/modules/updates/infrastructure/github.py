"""The releases of the project on GitHub."""
from __future__ import annotations

import platform
from importlib.metadata import PackageNotFoundError, version as _pkg_version

import httpx

from wildintel_publisher.modules.updates.domain.ports import Releases, ReleasesUnavailable

_GITHUB_RELEASES = "https://api.github.com/repos/wildintelproject/wildintel-publisher/releases"


class GitHubReleases(Releases):
    """``Releases`` from the installed package and GitHub."""

    def current(self) -> str:
        """See ``Releases.current``."""
        try:
            return _pkg_version("wildintel-publisher")
        except PackageNotFoundError:
            return "dev"

    def system(self) -> str:
        """See ``Releases.system``."""
        return platform.system()

    async def published(self) -> list[dict]:
        """See ``Releases.published``."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    _GITHUB_RELEASES, params={"per_page": 30}, headers={"Accept": "application/vnd.github+json"},
                )
                response.raise_for_status()
                return response.json()
        except Exception as exc:
            raise ReleasesUnavailable(str(exc)) from exc
