"""Where a product goes on Hugging Face Hub: an AI model to a repository of models, the rest to one of datasets."""
from __future__ import annotations

from wildintel_publisher.modules.products.domain.envelope import AI_MODEL

DATASET = "dataset"
MODEL = "model"

# The licences a card of the Hub may name, of those a product here can have; it refuses a card naming another.
_CARD_LICENSES = {
    "agpl-3.0", "apache-2.0", "bsd-2-clause", "bsd-3-clause", "cc-by-4.0", "cc-by-nc-4.0", "cc-by-nc-nd-4.0",
    "cc-by-nc-sa-4.0", "cc-by-nd-4.0", "cc-by-sa-4.0", "cc0-1.0", "gpl-2.0", "gpl-3.0", "lgpl-2.1", "lgpl-3.0", "mit",
    "mpl-2.0", "odbl", "odc-by", "pddl",
}


def hub_license(license_id: str) -> str:
    """How the card of a repository names a licence.

    Args:
        license_id: The SPDX identifier.

    Returns:
        The Hub's name for it, or ``other``.

    Examples:
        >>> hub_license("AGPL-3.0-only"), hub_license("CC-BY-4.0"), hub_license("LicenseRef-mine")
        ('agpl-3.0', 'cc-by-4.0', 'other')
    """
    name = license_id.lower().removesuffix("-only").removesuffix("-or-later")
    return name if name in _CARD_LICENSES else "other"


def hub_kind(product_type: str | None) -> str:
    """The kind of repository of a type of product.

    Args:
        product_type: The type, or None.

    Returns:
        ``model`` or ``dataset``.

    Examples:
        >>> hub_kind("ai_model"), hub_kind("yolo"), hub_kind(None)
        ('model', 'dataset', 'dataset')
    """
    return MODEL if product_type == AI_MODEL else DATASET


def hub_url(repo_id: str, kind: str = DATASET) -> str:
    """The page of a repository.

    Args:
        repo_id: ``user_or_organization/name``.
        kind: ``dataset`` or ``model``.

    Returns:
        Its address.

    Examples:
        >>> hub_url("me/lynx")
        'https://huggingface.co/datasets/me/lynx'
        >>> hub_url("me/detector", MODEL)
        'https://huggingface.co/me/detector'
    """
    return f"https://huggingface.co/{'' if kind == MODEL else 'datasets/'}{repo_id}"
