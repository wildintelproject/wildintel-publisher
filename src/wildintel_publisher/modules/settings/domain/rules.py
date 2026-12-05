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
    """A settings.toml written by an older version:
    - organizations used to live under [[CAMTRAPDP.organizations]], before
      they became shared by every product type — read from there
      (keeping any hand-edits) unless PRODUCT already has its own;
    - dataset_slug/dataset_name/description/license_* used to live under
      [TRAPPER], before they got their own [CAMTRAPDP] section — moved
      over unless CAMTRAPDP already sets them."""
    if not isinstance(data, dict):
        return data
    data = dict(data)
    camtrapdp = dict(data.get("CAMTRAPDP") or {})
    if "organizations" in camtrapdp:
        legacy_organizations = camtrapdp.pop("organizations")
        if "PRODUCT" not in data:
            data["PRODUCT"] = {"organizations": legacy_organizations}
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
    """The id of a new config: `name` made file-name safe, and unique among the existing ones.

    Raises:
        ValueError: if `name` has no letters or digits to name a file after.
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
    """A secret left blank in `new` keeps the saved one."""
    for field in fields:
        if not getattr(new, field):
            setattr(new, field, getattr(saved, field))
