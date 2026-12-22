"""ProductStore on disk, through the adapter of each product type."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wildintel_publisher.modules.products.domain.ports import ProductStore
from wildintel_publisher.modules.products.infrastructure import common, product


class DiskProductStore(ProductStore):
    """``ProductStore`` on disk, through the adapter of each type."""

    def product_types(self) -> list[str]:
        """See ``ProductStore.product_types``."""
        return product.registered_product_types()

    def generate_metadata(self, product_type: str, input_dir: Path, **options: Any) -> dict:
        """See ``ProductStore.generate_metadata``."""
        return product.generate_metadata_json(product_type, input_dir, **options)

    def completeness_data(self, product_type: str, input_dir: Path) -> dict:
        """See ``ProductStore.completeness_data``."""
        return product.get_adapter(product_type).completeness_data(input_dir)

    def read_metadata(self, input_dir: Path) -> dict:
        """See ``ProductStore.read_metadata``."""
        return product.read_metadata_json(input_dir)

    def has_metadata(self, input_dir: Path) -> bool:
        """See ``ProductStore.has_metadata``."""
        return product.metadata_path(input_dir).is_file()

    def update_metadata(self, input_dir: Path, updates: dict) -> dict:
        """See ``ProductStore.update_metadata``."""
        return product.update_metadata_json(input_dir, updates)

    def read_datapackage(self, input_dir: Path) -> dict:
        """See ``ProductStore.read_datapackage``."""
        return common.read_datapackage_metadata(input_dir)

    def update_datapackage(self, input_dir: Path, updates: dict) -> None:
        """See ``ProductStore.update_datapackage``."""
        common.update_datapackage_fields(input_dir, updates)

    def datapackage_path(self, input_dir: Path) -> Path:
        """See ``ProductStore.datapackage_path``."""
        path = input_dir / common.DATAPACKAGE_FILENAME
        if not path.is_file():
            raise FileNotFoundError(f"{path} not found.")
        return path
