"""Whether the app is up to date."""
from __future__ import annotations

from typing import Any

from wildintel_publisher.modules.updates.domain.ports import Releases, ReleasesUnavailable, UpdatesService
from wildintel_publisher.modules.updates.domain.rules import WEB_TAG_PREFIX, download_url, latest_web_release, parse_version


class UpdatesUseCases(UpdatesService):
    """``UpdatesService`` over the published releases."""

    def __init__(self, releases: Releases) -> None:
        """Sets up the use cases.

        Args:
            releases: Where the versions are read.
        """
        self._releases = releases

    def current_version(self) -> str:
        """See ``UpdatesService.current_version``."""
        return self._releases.current()

    async def check_for_update(self) -> dict[str, Any]:
        """See ``UpdatesService.check_for_update``."""
        current = self._releases.current()
        result = {
            "current": current, "latest": None, "update_available": False,
            "release_url": None, "download_url": None, "error": None,
        }
        if current == "dev":
            return result
        try:
            release = latest_web_release(await self._releases.published())
        except ReleasesUnavailable as exc:
            return {**result, "error": f"Could not check for updates: {exc}"}
        if release is None:
            return result
        latest = release["tag_name"].removeprefix(WEB_TAG_PREFIX)
        return {
            **result, "latest": latest, "update_available": parse_version(latest) > parse_version(current),
            "release_url": release.get("html_url"), "download_url": download_url(release, self._releases.system()),
        }
