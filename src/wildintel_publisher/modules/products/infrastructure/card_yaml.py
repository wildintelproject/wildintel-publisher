"""What the description files of the products (data.yaml, model.yaml, gallery.yaml) share."""
from __future__ import annotations

import re
from typing import Any

import yaml


def load_card_yaml(text: str) -> Any:
    """Reads one, keeping its version as it was written.

    YAML takes an unquoted ``version: 1.10`` for a number, which is 1.1: another version.

    Args:
        text: The file.

    Returns:
        What it holds.

    Raises:
        yaml.YAMLError: it is not YAML.

    Examples:
        >>> load_card_yaml("version: 1.10"), load_card_yaml("version: 2")
        ({'version': '1.10'}, {'version': '2'})
    """
    data = yaml.safe_load(text)
    if isinstance(data, dict) and isinstance(data.get("version"), (int, float)):
        data["version"] = yaml.load(text, Loader=yaml.BaseLoader)["version"]
    return data


def spdx_identifier(value: str | None) -> str | None:
    """Checks that a license is written as an identifier, which the address of its text is made of.

    Args:
        value: What was written.

    Returns:
        It, without spaces around; None if there is none.

    Raises:
        ValueError: it has spaces or other characters an SPDX identifier has not.

    Examples:
        >>> spdx_identifier(" CC-BY-4.0 ")
        'CC-BY-4.0'
    """
    value = (value or "").strip()
    if value and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.+-]*", value):
        raise ValueError(f"{value!r} is not an SPDX identifier: write it as CC-BY-4.0, Apache-2.0 or AGPL-3.0")
    return value or None
