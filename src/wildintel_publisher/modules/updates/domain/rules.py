"""Which release of the web app is the newest, and what of it to download."""
from __future__ import annotations

# The CLI and the web app are released independently (see CHANGELOG.md): the
# web app's own releases are the ones tagged web-vX.Y.Z.
WEB_TAG_PREFIX = "web-v"


def parse_version(v: str) -> tuple[int, ...]:
    """A version as numbers, to compare.

    Args:
        v: The version.

    Returns:
        Three at most; ``(0, 0, 0)`` for what is not one.

    Examples:
        >>> parse_version("v1.2.3-rc1"), parse_version("next")
        ((1, 2, 3), (0, 0, 0))
    """
    try:
        return tuple(int(x) for x in v.lstrip("v").split("-")[0].split(".")[:3])
    except (ValueError, AttributeError):
        return (0, 0, 0)


def download_url(release: dict, system: str) -> str | None:
    """Where to download a release for this system.

    Args:
        release: As GitHub gives it.
        system: As ``platform.system()`` says it.

    Returns:
        The asset of this system, else the page of the release.

    Examples:
        >>> download_url({"assets": [], "html_url": "https://example.org/r"}, "Linux")
        'https://example.org/r'
    """
    keyword = {"Windows": "windows", "Darwin": "macos"}.get(system, "linux")
    for asset in release.get("assets") or []:
        if keyword in asset.get("name", "").lower():
            return asset.get("browser_download_url")
    return release.get("html_url")


def latest_web_release(releases: list[dict]) -> dict | None:
    """The newest release of the web app, drafts and pre-releases left out.

    Args:
        releases: As GitHub gives them.

    Returns:
        It, or None.

    Examples:
        >>> latest_web_release([{"tag_name": "web-v1.9.0"}, {"tag_name": "web-v1.10.0"}, {"tag_name": "v9.0.0"}])["tag_name"]
        'web-v1.10.0'
    """
    candidates = [
        r for r in releases
        if r.get("tag_name", "").startswith(WEB_TAG_PREFIX) and not r.get("draft") and not r.get("prerelease")
    ]
    return max(candidates, key=lambda r: parse_version(r["tag_name"].removeprefix(WEB_TAG_PREFIX)), default=None)
