"""The folder each source is kept in, and the defaults of a fetch."""
from __future__ import annotations

import re

# Seconds. Generating a package without cache takes long on large projects; cloning and downloading too.
DEFAULT_TIMEOUT = 300
# Written in datapackage.json by a fetch of the web app; not a setting.
DEFAULT_VERSION = "1.0"
TRAPPER_ZIP_FILENAME = "camtrapdp.zip"


def is_url(value: str) -> bool:
    """Whether a text is an http(s) address.

    Args:
        value: The text.

    Returns:
        True when it starts as one.

    Examples:
        >>> is_url("https://example.org/a.zip"), is_url("/home/me/a.zip")
        (True, False)
    """
    return value.startswith("http://") or value.startswith("https://")


def archive_slug(url: str) -> str:
    """The folder of a zip fetched from an address.

    Args:
        url: The address.

    Returns:
        The name of the file without ``.zip``, made file-name safe; ``camtrapdp`` if nothing is left.

    Examples:
        >>> archive_slug("https://example.org/data/camtrapdp-remote.ZIP")
        'camtrapdp-remote'
        >>> archive_slug("https://example.org/lynx 2024.zip/")
        'lynx-2024'
    """
    name = url.rstrip("/").rsplit("/", 1)[-1]
    name = re.sub(r"\.zip$", "", name, flags=re.IGNORECASE)
    return re.sub(r"[^\w.-]", "-", name).strip("-") or "camtrapdp"


def repository_slug(url: str) -> str:
    """The folder of a clone.

    Args:
        url: The repository, as git takes it.

    Returns:
        Its name without ``.git``, made file-name safe; ``repository`` if nothing is left.

    Examples:
        >>> repository_slug("https://github.com/user/repo.git"), repository_slug("git@host:repo.git")
        ('repo', 'repo')
    """
    name = url.rstrip("/").rsplit("/", 1)[-1]
    if "/" not in name:
        name = name.rsplit(":", 1)[-1]  # scp-like git@host:path
    name = re.sub(r"\.git$", "", name)
    return re.sub(r"[^\w.-]", "-", name).strip("-") or "repository"


def trapper_slug(project_id: int, deployment_id: str, include_events: bool) -> str:
    """The folder of a package of Trapper: one per project, deployment and events, the only things the wizard varies.

    Title, description, version and licence are not part of it: changing them from the command line without ``--clear-cache``
    serves the copy already there.

    Args:
        project_id: The classification project.
        deployment_id: The deployment; blank for all.
        include_events: Whether the events are in the package.

    Returns:
        The name.

    Examples:
        >>> trapper_slug(7, "r0007/dona", True), trapper_slug(7, "", False)
        ('project-7-r0007-dona-events1', 'project-7-all-events0')
    """
    deployment = re.sub(r"[^\w.-]", "-", deployment_id).strip("-") or "all"
    return f"project-{project_id}-{deployment}-events{int(include_events)}"


def agouti_slug(project_id: str) -> str:
    """The folder of the package of an Agouti project; never a path, whatever the id holds.

    Args:
        project_id: The project.

    Returns:
        The name.

    Examples:
        >>> agouti_slug("../x")
        'agouti--x'
    """
    return "agouti-" + re.sub(r"[^0-9A-Za-z_-]+", "-", project_id)
