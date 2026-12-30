"""YoloDatasets on disk (see yolo_adapter)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wildintel_publisher.modules.products.domain.ports import YoloDatasets
from wildintel_publisher.modules.products.infrastructure import yolo_adapter, yolo_archives


class DiskYoloDatasets(YoloDatasets):
    """``YoloDatasets`` on disk, through ``yolo_adapter``."""

    def ndjson_in(self, folder: Path) -> Path | None:
        """See ``YoloDatasets.ndjson_in``."""
        return yolo_archives.ndjson_in(folder)

    def extract_source(self, source: str, target: Path) -> Path:
        """See ``YoloDatasets.extract_source``."""
        return yolo_archives.extract_source(source, target)

    def create_working_copy(self, source: Path, target: Path) -> Path:
        """See ``YoloDatasets.create_working_copy``."""
        return yolo_adapter.create_working_copy(source, target)

    def check(self, dataset: Path) -> list[str]:
        """See ``YoloDatasets.check``."""
        return yolo_adapter.check_dataset(dataset)

    def class_names(self, dataset: Path) -> Any:
        """See ``YoloDatasets.class_names``."""
        return yolo_adapter.parse_data_yaml(dataset).names

    def split_image_counts(self, dataset: Path) -> dict:
        """See ``YoloDatasets.split_image_counts``."""
        return yolo_adapter.split_image_counts(dataset)

    def read_fields(self, dataset: Path) -> dict:
        """See ``YoloDatasets.read_fields``."""
        return yolo_adapter.read_editable_fields(dataset)

    def update_fields(self, dataset: Path, fields: Any) -> None:
        """See ``YoloDatasets.update_fields``."""
        yolo_adapter.update_editable_fields(dataset, fields)

    def removes_gps(self, dataset: Path) -> bool:
        """See ``YoloDatasets.removes_gps``."""
        return yolo_adapter.removes_gps(dataset)

    def set_remove_gps(self, dataset: Path, remove: bool) -> None:
        """See ``YoloDatasets.set_remove_gps``."""
        yolo_adapter.set_remove_gps(dataset, remove)

    def structure_checks(self, dataset: Path) -> list[dict]:
        """See ``YoloDatasets.structure_checks``."""
        return yolo_adapter.structure_checks(dataset)

    def deep_checks(self, dataset: Path, checks: list[str]) -> list[dict]:
        """See ``YoloDatasets.deep_checks``."""
        return yolo_adapter.run_deep_checks(dataset, checks)

    def root(self, dataset: Path) -> Path:
        """See ``YoloDatasets.root``."""
        return yolo_adapter.dataset_root(dataset)
