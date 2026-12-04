"""The metadata of a product, before it is published."""
from __future__ import annotations

from pathlib import Path

from wildintel_publisher.modules.products.domain.homepage import hfh_repo_id_of
from wildintel_publisher.modules.products.domain.ports import Desktop, ProductMetadataService, ProductStore

DATAPACKAGE_FIELDS = ("name", "title", "description", "version", "homepage", "contributors")


class MetadataUseCases(ProductMetadataService):
    def __init__(self, store: ProductStore, desktop: Desktop) -> None:
        self._store, self._desktop = store, desktop

    def product_types(self) -> list[str]:
        return self._store.product_types()

    def generate(
        self, product_type: str, input_dir: Path, *, anonymize_coordinates: bool = False, coordinate_decimals: int = 2,
        randomize_media_ids: bool = False, media_id_domain: str = "localhost",
    ) -> dict:
        return self._store.generate_metadata(
            product_type, input_dir, anonymize_coordinates=anonymize_coordinates, coordinate_decimals=coordinate_decimals,
            randomize_media_ids=randomize_media_ids, media_id_domain=media_id_domain,
        )

    def read(self, input_dir: Path) -> dict:
        return self._store.read_metadata(input_dir)

    def update(self, input_dir: Path, updates: dict) -> dict:
        return self._store.update_metadata(input_dir, updates)

    def summary(self, input_dir: Path) -> dict:
        if not self._store.has_metadata(input_dir):
            raise FileNotFoundError(f"{input_dir / 'metadata.json'} not found.")
        data = self._store.read_metadata(input_dir)
        return {
            **{key: data.get(key) for key in ("product_type", "title", "description", "version", "license")},
            "authors": data.get("authors") or [], "homepage": data.get("homepage"),
            "hfh_repo_id": hfh_repo_id_of(data.get("homepage")),
        }

    def read_datapackage_fields(self, input_dir: Path) -> dict:
        # The contributors with every field they have, so that editing a role keeps the rest.
        data = self._store.read_datapackage(input_dir)
        return {key: data.get(key) for key in DATAPACKAGE_FIELDS}

    def update_datapackage(self, input_dir: Path, updates: dict) -> None:
        self._store.update_datapackage(input_dir, updates)

    def datapackage_path(self, input_dir: Path) -> Path:
        return self._store.datapackage_path(input_dir)

    def open_folder(self, path: Path) -> None:
        self._desktop.open_folder(path)
