"""What the "homepage" of a product says."""
from __future__ import annotations

import re

_HFH_DATASET = re.compile(r"^https://huggingface\.co/datasets/([^/]+/[^/]+)/?$")


def hfh_repo_id_of(homepage: str | None) -> str | None:
    """The Hugging Face dataset the media were mirrored to, if the homepage is one (a link-mode publication leaves none)."""
    match = _HFH_DATASET.match(homepage) if homepage else None
    return match.group(1) if match else None
