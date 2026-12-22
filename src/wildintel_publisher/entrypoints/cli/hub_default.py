"""Which Hugging Face dataset a command links when none is given."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from wildintel_publisher.modules.products.domain.envelope import CAMTRAPDP, METADATA_FILENAME


def hub_repo_to_link(explicit: Optional[str], directory: Path, default: Optional[str]) -> Optional[str]:
    """The Hugging Face dataset a record is linked to.

    The one of the settings is the home of the images of a Camtrap DP. Any other product goes whole into the record, so linking it to
    the repository of the settings would point to a dataset that does not hold it: it needs to be asked for.

    Args:
        explicit: What the user gave.
        directory: The folder with the ``metadata.json`` of the product.
        default: The repository of the settings.

    Returns:
        The repository, or None.

    Examples:
        >>> from pathlib import Path
        >>> hub_repo_to_link("a/b", Path("."), "x/y"), hub_repo_to_link(None, Path("/nonexistent"), "x/y")
        ('a/b', 'x/y')
    """
    if explicit:
        return explicit
    try:
        product_type = json.loads((directory / METADATA_FILENAME).read_text(encoding="utf-8")).get("product_type")
    except (OSError, ValueError, AttributeError):
        return default
    return default if product_type == CAMTRAPDP else None
