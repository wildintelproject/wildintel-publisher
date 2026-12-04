"""ProductStore on disk, through the adapter of each product type."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wildintel_publisher.modules.products.domain.ports import ProductStore
from wildintel_publisher.modules.products.infrastructure import common, product


class DiskProductStore(ProductStore):
    def product_types(self) -> list[str]:
        return product.registered_product_types()

    def generate_metadata(self, product_type: str, input_dir: Path, **options: Any) -> dict:
        return product.generate_metadata_json(product_type, input_dir, **options)

    def read_metadata(self, input_dir: Path) -> dict:
        return product.read_metadata_json(input_dir)

    def has_metadata(self, input_dir: Path) -> bool:
        return product.metadata_path(input_dir).is_file()

    def update_metadata(self, input_dir: Path, updates: dict) -> dict:
        return product.update_metadata_json(input_dir, updates)

    def read_datapackage(self, input_dir: Path) -> dict:
        return common.read_datapackage_metadata(input_dir)

    def update_datapackage(self, input_dir: Path, updates: dict) -> None:
        common.update_datapackage_fields(input_dir, updates)

    def datapackage_path(self, input_dir: Path) -> Path:
        path = input_dir / common.DATAPACKAGE_FILENAME
        if not path.is_file():
            raise FileNotFoundError(f"{path} not found.")
        return path
