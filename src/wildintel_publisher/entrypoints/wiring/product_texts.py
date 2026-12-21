"""The texts the settings add to the README of a product."""
from __future__ import annotations

from wildintel_publisher.entrypoints import config


def readme_extras(product_type: str) -> dict[str, str]:
    """What settings.toml adds to the README of a type of product, read anew each time.

    Args:
        product_type: The type of the product.

    Returns:
        The texts by the name the template uses; none for a type with nothing to add.
    """
    if product_type == "yolo":
        return {"acknowledgements_suffix": config.load_settings().PRODUCT.yolo.acknowledgements_suffix or ""}
    return {}
