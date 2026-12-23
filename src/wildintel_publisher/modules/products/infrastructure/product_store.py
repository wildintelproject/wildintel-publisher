"""ProductStore on disk, through the adapter of each product type."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from wildintel_publisher.modules.products.domain.ports import ProductStore
from wildintel_publisher.modules.products.infrastructure import common, product
from wildintel_publisher.shared.errors import InvalidProduct


class DiskProductStore(ProductStore):
    """``ProductStore`` on disk, through the adapter of each type."""

    def product_types(self) -> list[str]:
        """See ``ProductStore.product_types``."""
        return product.registered_product_types()

    def generate_metadata(self, product_type: str, input_dir: Path, **options: Any) -> dict:
        """See ``ProductStore.generate_metadata``."""
        return product.generate_metadata_json(product_type, input_dir, **options)

    def camtrapdp_tables(self, input_dir: Path) -> dict:
        """See ``ProductStore.camtrapdp_tables``."""
        descriptor = input_dir / common.DATAPACKAGE_FILENAME
        if not descriptor.is_file():
            raise InvalidProduct(f"{descriptor} not found: this is not a Camtrap DP.")
        try:
            datapackage = json.loads(descriptor.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise InvalidProduct(f"{descriptor} is not valid JSON: {exc}") from exc
        tables = {}
        for key, name in (("deployments", common.DEPLOYMENTS_CSV_FILENAME), ("media", common.MEDIA_CSV_FILENAME), ("observations", common.OBSERVATIONS_CSV_FILENAME)):
            path = input_dir / name
            tables[key] = common.read_csv(path)[1] if path.is_file() else []
        return {"datapackage": datapackage, **tables}

    def source_checks(self, product_type: str) -> list[dict]:
        """See ``ProductStore.source_checks``."""
        return product.get_adapter(product_type).source_checks()

    def run_source_checks(self, product_type: str, input_dir: Path, checks: list[str]) -> list[dict]:
        """See ``ProductStore.run_source_checks``."""
        return product.get_adapter(product_type).run_source_checks(input_dir, checks)

    def completeness_data(self, product_type: str, input_dir: Path) -> dict:
        """See ``ProductStore.completeness_data``.

        The git tag a software was checked out at is only in ``metadata.json``, which ``generate_metadata`` writes after the
        checkout, so it is taken from there when the product has one.
        """
        data = product.get_adapter(product_type).completeness_data(input_dir)
        if product.metadata_path(input_dir).is_file():
            tag = product.read_metadata_json(input_dir).get("release_tag")
            if tag and not data.get("release_tag"):
                data = {**data, "release_tag": tag}
        return data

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
