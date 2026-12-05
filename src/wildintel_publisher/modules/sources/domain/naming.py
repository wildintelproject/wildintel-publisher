"""The folder each source is kept in, and the defaults of a fetch."""
from __future__ import annotations

import re

# Seconds. Generating a package without cache takes long on large projects; cloning and downloading too.
DEFAULT_TIMEOUT = 300
# Written in datapackage.json by a fetch of the web app; not a setting.
DEFAULT_VERSION = "1.0"
TRAPPER_ZIP_FILENAME = "camtrapdp.zip"


def is_url(value: str) -> bool:
    return value.startswith("http://") or value.startswith("https://")


def archive_slug(url: str) -> str:
    """'https://.../camtrapdp-remote.zip' -> 'camtrapdp-remote'."""
    name = url.rstrip("/").rsplit("/", 1)[-1]
    name = re.sub(r"\.zip$", "", name, flags=re.IGNORECASE)
    return re.sub(r"[^\w.-]", "-", name).strip("-") or "camtrapdp"


def repository_slug(url: str) -> str:
    """'https://github.com/user/repo.git' and 'git@host:group/repo.git' -> 'repo'."""
    name = url.rstrip("/").rsplit("/", 1)[-1]
    if "/" not in name:
        name = name.rsplit(":", 1)[-1]  # scp-like git@host:path
    name = re.sub(r"\.git$", "", name)
    return re.sub(r"[^\w.-]", "-", name).strip("-") or "repository"


def trapper_slug(project_id: int, deployment_id: str, include_events: bool) -> str:
    """One folder per project, deployment and events, the only things the wizard varies. Title, description, version and
    license are not part of it: changing them from the CLI without --clear-cache serves the cached copy."""
    deployment = re.sub(r"[^\w.-]", "-", deployment_id).strip("-") or "all"
    return f"project-{project_id}-{deployment}-events{int(include_events)}"


def agouti_slug(project_id: str) -> str:
    """The folder of an Agouti project's package; never a path, whatever the id holds."""
    return "agouti-" + re.sub(r"[^0-9A-Za-z_-]+", "-", project_id)
