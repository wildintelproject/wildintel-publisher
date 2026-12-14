"""The rules of the settings: how a config is named, which folder is used, what a blank secret means and how a file
written by an older version is read."""
from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Any

from wildintel_publisher.shared.errors import InvalidValue

DEFAULT_CONFIG_ID = "default"
DEFAULT_CONFIG_NAME = "Default config"

# Campos que antes vivían en TRAPPER y ahora en CAMTRAPDP (ver CamtrapDPSettings).
_MOVED_TO_CAMTRAPDP = (
    "dataset_slug", "dataset_name", "description", "license_id", "license_name", "license_url",
)


# Campos que antes vivían directamente en S3 y ahora en cada S3Remote.
_S3_REMOTE_FIELDS = (
    "endpoint_url", "region", "bucket", "prefix", "public_base_url", "access_key", "secret_key", "verify_ssl",
)


def migrate_legacy_layout(data: Any) -> Any:
    """Reads a settings file written by an older version as the current one is laid out.

    Organizations move from ``CAMTRAPDP`` to ``PRODUCT`` (unless it has its own), the fields of a dataset from ``TRAPPER`` to
    ``CAMTRAPDP`` (unless set there), the credentials of Zenodo, B2SHARE and GBIF to the ones of the environment selected, and
    the one S3 connection to the first of the remotes.

    Args:
        data: What the file holds.

    Returns:
        The same laid out as now, as a new dict; what is not a dict, as it is.

    Examples:
        >>> old = {"ZENODO": {"environment": "production", "token": "t"}, "TRAPPER": {"description": "Lynx"}}
        >>> migrate_legacy_layout(old) == {
        ...     "ZENODO": {"environment": "production", "production_token": "t"}, "TRAPPER": {}, "CAMTRAPDP": {"description": "Lynx"}}
        True
        >>> migrate_legacy_layout({"S3": {"bucket": "b"}})["S3"]["remotes"]
        [{'id': 'default', 'name': 'Default', 'bucket': 'b'}]
    """
    if not isinstance(data, dict):
        return data
    data = dict(data)
    camtrapdp = dict(data.get("CAMTRAPDP") or {})
    if "organizations" in camtrapdp:
        legacy_organizations = camtrapdp.pop("organizations")
        product = data.get("PRODUCT")
        product = dict(product) if isinstance(product, dict) else {}
        # Its own, if it has any; a PRODUCT written for the authors alone does not hold them back.
        if not product.get("organizations"):
            product["organizations"] = legacy_organizations
        data["PRODUCT"] = product
    trapper = data.get("TRAPPER")
    if isinstance(trapper, dict) and any(field in trapper for field in _MOVED_TO_CAMTRAPDP):
        trapper = dict(trapper)
        for field in _MOVED_TO_CAMTRAPDP:
            if field in trapper:
                camtrapdp.setdefault(field, trapper.pop(field))
        data["TRAPPER"] = trapper
    if camtrapdp or "CAMTRAPDP" in data:
        data["CAMTRAPDP"] = camtrapdp
    # These fields used to be one single value, whichever environment was selected — it becomes the one of
    # that environment (GBIF.environment's own default, sandbox, included).
    for section, legacy_fields in (
        ("ZENODO", ("token", "communities")),
        ("B2SHARE", ("token", "community_id")),
        ("GBIF", ("username", "password", "publishing_organization_key", "installation_key")),
    ):
        block = data.get(section)
        if isinstance(block, dict) and any(f in block for f in legacy_fields):
            block = dict(block)
            environment = block.get("environment") or "sandbox"
            for f in legacy_fields:
                if f in block:
                    block.setdefault(f"{environment}_{f}", block.pop(f))
            data[section] = block
    s3 = data.get("S3")
    if isinstance(s3, dict) and "remotes" not in s3 and any(f in s3 for f in _S3_REMOTE_FIELDS):
        # The S3 section used to hold one single connection — it becomes
        # the first of the saved remotes.
        s3 = dict(s3)
        legacy = {f: s3.pop(f) for f in _S3_REMOTE_FIELDS if f in s3}
        s3["remotes"] = [{"id": "default", "name": "Default", **legacy}]
        data["S3"] = s3
    return data


def new_config_id(name: str, existing: Iterable[str]) -> str:
    """The id of a new config: its name made file-name safe, and unique among the existing ones.

    Args:
        name: What the person calls it.
        existing: The ids taken.

    Returns:
        The id, with a number at its end when the plain one is taken.

    Raises:
        InvalidValue: if the name has no letters or digits to name a file after.

    Examples:
        >>> new_config_id("My project!", ["default"])
        'my-project'
        >>> new_config_id("My project", ["my-project", "my-project-2"])
        'my-project-3'
    """
    base = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    if not base:
        raise InvalidValue("A config needs a name with at least one letter or digit.")
    taken = set(existing)
    config_id, suffix = base, 2
    while config_id in taken:
        config_id, suffix = f"{base}-{suffix}", suffix + 1
    return config_id


def keep_blank_secrets(new: Any, saved: Any, fields: Iterable[str]) -> None:
    """Gives each secret left blank the value saved.

    Args:
        new: The record about to be saved; changed in place.
        saved: The record as saved.
        fields: Its secret fields.

    Examples:
        >>> from types import SimpleNamespace
        >>> new = SimpleNamespace(token="", password="changed")
        >>> keep_blank_secrets(new, SimpleNamespace(token="kept", password="old"), ["token", "password"])
        >>> new.token, new.password
        ('kept', 'changed')
    """
    for field in fields:
        if not getattr(new, field):
            setattr(new, field, getattr(saved, field))


def mask_secrets(data: dict[str, Any], secret_fields: dict[str, list[str]]) -> dict[str, Any]:
    """Replaces each secret by whether it is saved: ``token`` becomes ``has_token``.

    Args:
        data: The settings as a dict, section by section; changed in place.
        secret_fields: The secret fields of each section; ``S3.remotes`` names those of each saved remote.

    Returns:
        ``data``.

    Examples:
        >>> mask_secrets({"HFH": {"token": "hf_x", "repo_id": "a/b"}}, {"HFH": ["token"]})
        {'HFH': {'repo_id': 'a/b', 'has_token': True}}
        >>> mask_secrets({"S3": {"remotes": [{"id": "r", "secret_key": ""}]}}, {"S3.remotes": ["secret_key"]})
        {'S3': {'remotes': [{'id': 'r', 'has_secret_key': False}]}}
    """
    for section, fields in secret_fields.items():
        # S3 keeps its secrets per saved remote, not in the section itself.
        records = data["S3"]["remotes"] if section == "S3.remotes" else [data[section]]
        for record in records:
            for field in fields:
                record[f"has_{field}"] = bool(record.pop(field))
    return data
