"""YoloDatasets on disk (see yolo_adapter)."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wildintel_publisher.modules.products.domain.ports import YoloDatasets
from wildintel_publisher.modules.products.infrastructure import yolo_adapter


class DiskYoloDatasets(YoloDatasets):
    """YoloDatasets on disk, through yolo_adapter."""

    def create_working_copy(self, source: Path, target: Path) -> Path:
        """Copies what may be edited and leaves the source untouched."""
        return yolo_adapter.create_working_copy(source, target)

    def check(self, dataset: Path) -> list[str]:
        """Validates the dataset and gives its warnings."""
        return yolo_adapter.check_dataset(dataset)

    def class_names(self, dataset: Path) -> Any:
        """The classes data.yaml names."""
        return yolo_adapter.parse_data_yaml(dataset).names

    def split_image_counts(self, dataset: Path) -> dict:
        """How many images each split has."""
        return yolo_adapter.split_image_counts(dataset)

    def read_fields(self, dataset: Path) -> dict:
        """The editable keys of data.yaml."""
        return yolo_adapter.read_editable_fields(dataset)

    def update_fields(self, dataset: Path, fields: Any) -> None:
        """Writes those keys."""
        yolo_adapter.update_editable_fields(dataset, fields)

    def structure_checks(self, dataset: Path) -> list[dict]:
        """Each structural requirement and whether it holds."""
        return yolo_adapter.structure_checks(dataset)

    def deep_checks(self, dataset: Path, checks: list[str]) -> list[dict]:
        """The checks asked for, over every image."""
        return yolo_adapter.run_deep_checks(dataset, checks)

    def root(self, dataset: Path) -> Path:
        """Where the images and labels really are."""
        return yolo_adapter.dataset_root(dataset)
