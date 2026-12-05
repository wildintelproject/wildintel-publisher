"""What the "homepage" of a product says."""
from __future__ import annotations

import re

_HFH_DATASET = re.compile(r"^https://huggingface\.co/datasets/([^/]+/[^/]+)/?$")


def hfh_repo_id_of(homepage: str | None) -> str | None:
    """The Hugging Face dataset the media were mirrored to, if the homepage is one.

    Args:
        homepage: The homepage, or None.

    Returns:
        ``owner/name``, or None.

    Examples:
        >>> hfh_repo_id_of("https://huggingface.co/datasets/me/lynx"), hfh_repo_id_of("https://example.org")
        ('me/lynx', None)
    """
    match = _HFH_DATASET.match(homepage) if homepage else None
    return match.group(1) if match else None
