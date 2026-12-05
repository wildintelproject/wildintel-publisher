"""The version of the app that runs, and whether GitHub has a newer one of the web app."""
from __future__ import annotations

import platform
from importlib.metadata import PackageNotFoundError, version as _pkg_version
from typing import Any

import httpx

_GITHUB_RELEASES = "https://api.github.com/repos/wildintelproject/wildintel-publisher/releases"
# The CLI and the web app are released independently (see CHANGELOG.md): the
# web app's own releases are the ones tagged web-vX.Y.Z.
_WEB_TAG_PREFIX = "web-v"


def current_version() -> str:
    """The installed version.

    Returns:
        It, or ``dev`` when the app runs from its sources.
    """
    try:
        return _pkg_version("wildintel-publisher")
    except PackageNotFoundError:
        return "dev"


def _parse(v: str) -> tuple[int, ...]:
    """A version as numbers, to compare.

    Args:
        v: The version.

    Returns:
        Three at most; ``(0, 0, 0)`` for what is not one.

    Examples:
        >>> _parse("v1.2.3-rc1"), _parse("next")
        ((1, 2, 3), (0, 0, 0))
    """
    try:
        return tuple(int(x) for x in v.lstrip("v").split("-")[0].split(".")[:3])
    except (ValueError, AttributeError):
        return (0, 0, 0)


def _platform_keyword() -> str:
    """The word the release assets of this system have in their name.

    Returns:
        ``windows``, ``macos`` or ``linux``.
    """
    return {"Windows": "windows", "Darwin": "macos"}.get(platform.system(), "linux")


def _download_url(release: dict) -> str | None:
    """Where to download a release for this system.

    Args:
        release: As GitHub gives it.

    Returns:
        The asset of this system, else the page of the release.

    Examples:
        >>> _download_url({"assets": [], "html_url": "https://example.org/r"})
        'https://example.org/r'
    """
    keyword = _platform_keyword()
    for asset in release.get("assets") or []:
        if keyword in asset.get("name", "").lower():
            return asset.get("browser_download_url")
    return release.get("html_url")


def _latest_web_release(releases: list[dict]) -> dict | None:
    """The newest release of the web app, drafts and pre-releases left out.

    Args:
        releases: As GitHub gives them.

    Returns:
        It, or None.

    Examples:
        >>> _latest_web_release([{"tag_name": "web-v1.9.0"}, {"tag_name": "web-v1.10.0"}, {"tag_name": "v9.0.0"}])["tag_name"]
        'web-v1.10.0'
    """
    candidates = [
        r for r in releases
        if r.get("tag_name", "").startswith(_WEB_TAG_PREFIX) and not r.get("draft") and not r.get("prerelease")
    ]
    return max(candidates, key=lambda r: _parse(r["tag_name"].removeprefix(_WEB_TAG_PREFIX)), default=None)


async def check_for_update() -> dict[str, Any]:
    """Whether a newer release of the web app exists.

    Returns:
        {"current", "latest", "update_available", "release_url", "download_url", "error"}. "error" says it could not be
        found out (offline, GitHub's rate limit...), which is not the same as being up to date.
    """
    current = current_version()
    result = {
        "current": current, "latest": None, "update_available": False,
        "release_url": None, "download_url": None, "error": None,
    }
    if current == "dev":
        return result

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            r = await client.get(
                _GITHUB_RELEASES, params={"per_page": 30}, headers={"Accept": "application/vnd.github+json"},
            )
            r.raise_for_status()
            release = _latest_web_release(r.json())
    except Exception as exc:
        return {**result, "error": f"Could not check for updates: {exc}"}

    if release is None:
        return result
    latest = release["tag_name"].removeprefix(_WEB_TAG_PREFIX)
    return {
        **result, "latest": latest, "update_available": _parse(latest) > _parse(current),
        "release_url": release.get("html_url"), "download_url": _download_url(release),
    }
