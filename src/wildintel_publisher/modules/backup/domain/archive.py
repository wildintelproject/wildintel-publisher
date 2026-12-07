"""The rules of a backup: what it holds, which names its files may have and what a config keeps in it.

A backup is a ``.zip`` of JSON files: ``manifest.json``, ``configs/<id>.json``, ``publications/<id>.json`` and, when
asked for, ``reports/<id>.json``."""
from __future__ import annotations

import copy
import re
from typing import Any

FORMAT = "wildintel-publisher-backup"
VERSION = 1
MANIFEST = "manifest.json"
KINDS = ("configs", "publications", "reports")
# Folders of one computer, which mean nothing in another.
LOCAL_FIELDS = {"GENERAL": ["reports_dir", "sessions_dir"]}
# No separators, and no dot to start with: a name never leaves its folder.
_ENTRY = re.compile(r"(configs|publications|reports)/([^/\\.\x00][^/\\\x00]{0,200})\.json")
_REMOTES = "S3.remotes"


class BackupError(ValueError):
    """Why a backup cannot be read or restored, for the person."""


def entry_name(kind: str, item_id: str) -> str:
    """The file of an item inside a backup.

    Args:
        kind: One of ``KINDS``.
        item_id: Its id.

    Returns:
        The name.

    Examples:
        >>> entry_name("configs", "default")
        'configs/default.json'
    """
    return f"{kind}/{item_id}.json"


def entry_of(name: str) -> tuple[str, str]:
    """Which item a file of a backup is.

    Args:
        name: The name of the file.

    Returns:
        Its kind and its id.

    Raises:
        BackupError: no backup has a file with that name.

    Examples:
        >>> entry_of("reports/20261201-090000_validation_dona.json")
        ('reports', '20261201-090000_validation_dona')
        >>> entry_of("configs/../../x.json")
        Traceback (most recent call last):
        ...
        wildintel_publisher.modules.backup.domain.archive.BackupError: That backup has a file that is not part of one: configs/../../x.json
    """
    found = _ENTRY.fullmatch(name)
    if not found:
        raise BackupError(f"That backup has a file that is not part of one: {name}")
    return found.group(1), found.group(2)


def checked_manifest(manifest: Any) -> dict:
    """The manifest of a backup this version can read.

    Args:
        manifest: What the file says.

    Returns:
        It.

    Raises:
        BackupError: it is not of a backup of this app, or of a newer version of it.

    Examples:
        >>> checked_manifest({"format": FORMAT, "version": 1})["version"]
        1
        >>> checked_manifest({"format": FORMAT, "version": 2})
        Traceback (most recent call last):
        ...
        wildintel_publisher.modules.backup.domain.archive.BackupError: That backup was made by a newer version of the app: update it to restore it.
    """
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT or not isinstance(manifest.get("version"), int):
        raise BackupError("That file is not a backup of WildINTEL Publisher.")
    if manifest["version"] > VERSION:
        raise BackupError("That backup was made by a newer version of the app: update it to restore it.")
    return manifest


def config_for_a_backup(settings: dict, secrets: dict[str, list[str]]) -> dict:
    """A config without its secrets and the folders of this computer.

    Args:
        settings: The settings, as a dict.
        secrets: The secret fields by section; ``"S3.remotes"`` for those of each remote.

    Returns:
        A copy without them.

    Examples:
        >>> config_for_a_backup({"HFH": {"token": "t", "username": "u"}, "GENERAL": {"reports_dir": "/r"}}, {"HFH": ["token"]})
        {'HFH': {'username': 'u'}, 'GENERAL': {}}
    """
    out = copy.deepcopy(settings)
    for fields in (secrets, LOCAL_FIELDS):
        for section, names in fields.items():
            if section != _REMOTES:
                for name in names:
                    out.get(section, {}).pop(name, None)
    for remote in out.get("S3", {}).get("remotes", []):
        for name in secrets.get(_REMOTES, []):
            remote.pop(name, None)
    return out


def config_restored(current: dict, backed: dict, secrets: dict[str, list[str]]) -> dict:
    """The config of a backup, with the secrets and folders this computer has.

    Args:
        current: The settings here.
        backed: Those of the backup.
        secrets: The secret fields by section; ``"S3.remotes"`` for those of each remote.

    Returns:
        What to save. A remote of S3 keeps the keys of the one with its id.

    Examples:
        >>> config_restored({"HFH": {"token": "mine", "username": "a"}}, {"HFH": {"username": "b"}}, {"HFH": ["token"]})
        {'HFH': {'username': 'b', 'token': 'mine'}}
    """
    out = config_for_a_backup(backed, secrets)
    for fields in (secrets, LOCAL_FIELDS):
        for section, names in fields.items():
            if section != _REMOTES and section in current:
                for name in names:
                    if name in current[section]:
                        out.setdefault(section, {})[name] = current[section][name]
    mine = {remote.get("id"): remote for remote in current.get("S3", {}).get("remotes", [])}
    for remote in out.get("S3", {}).get("remotes", []):
        for name in secrets.get(_REMOTES, []):
            if name in mine.get(remote.get("id"), {}):
                remote[name] = mine[remote.get("id")][name]
    return out
