"""ProductStore on disk, through the adapter of each product type."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wildintel_publisher.modules.products.domain.ports import ProductStore
from wildintel_publisher.modules.products.infrastructure import common, product


class DiskProductStore(ProductStore):
    """ProductStore on disk."""

    def product_types(self) -> list[str]:
        """Those with a registered adapter."""
        return product.registered_product_types()

    def generate_metadata(self, product_type: str, input_dir: Path, **options: Any) -> dict:
        """Writes metadata.json through the adapter of the type."""
        return product.generate_metadata_json(product_type, input_dir, **options)

    def read_metadata(self, input_dir: Path) -> dict:
        """Reads and validates metadata.json."""
        return product.read_metadata_json(input_dir)

    def has_metadata(self, input_dir: Path) -> bool:
        """Whether there is a metadata.json."""
        return product.metadata_path(input_dir).is_file()

    def update_metadata(self, input_dir: Path, updates: dict) -> dict:
        """Rewrites metadata.json with the changes."""
        return product.update_metadata_json(input_dir, updates)

    def read_datapackage(self, input_dir: Path) -> dict:
        """Reads datapackage.json; empty if there is none that can be read."""
        return common.read_datapackage_metadata(input_dir)

    def update_datapackage(self, input_dir: Path, updates: dict) -> None:
        """Rewrites datapackage.json with the changes."""
        common.update_datapackage_fields(input_dir, updates)

    def datapackage_path(self, input_dir: Path) -> Path:
        """Raises FileNotFoundError if there is no datapackage.json."""
        path = input_dir / common.DATAPACKAGE_FILENAME
        if not path.is_file():
            raise FileNotFoundError(f"{path} not found.")
        return path
