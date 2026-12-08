"""What the "homepage" of a product says."""
from __future__ import annotations

import re

# A dataset or a model; spaces are neither, and "datasets/<owner>" alone is not a model.
_HFH_REPO = re.compile(r"^https://huggingface\.co/(?:datasets/|(?!datasets/|spaces/))([^/]+/[^/]+)/?$")


def hfh_repo_id_of(homepage: str | None) -> str | None:
    """The Hugging Face repository the product was mirrored to, if the homepage is one.

    Args:
        homepage: The homepage, or None.

    Returns:
        ``owner/name``, or None.

    Examples:
        >>> hfh_repo_id_of("https://huggingface.co/datasets/me/lynx"), hfh_repo_id_of("https://example.org")
        ('me/lynx', None)
    """
    match = _HFH_REPO.match(homepage) if homepage else None
    return match.group(1) if match else None
