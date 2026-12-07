"""What the record reads of a product, from its files."""
from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Any

from wildintel_publisher.modules.products.domain.envelope import CAMTRAPDP, YOLO
from wildintel_publisher.modules.products.domain.ports import ProductMetadataService, YoloService
from wildintel_publisher.modules.publications.domain.ports import ProductFacts

logger = logging.getLogger(__name__)

_TABLES = {"deployments": "deployments.csv", "media": "media.csv", "observations": "observations.csv"}


class DiskProductFacts(ProductFacts):
    """``ProductFacts`` over the services of the products."""

    def __init__(self, products: ProductMetadataService, yolo: YoloService) -> None:
        """Sets up the reading.

        Args:
            products: The metadata of the products.
            yolo: The YOLO datasets.
        """
        self._products, self._yolo = products, yolo

    def metadata(self, input_dir: Path) -> dict[str, Any]:
        """See ``ProductFacts.metadata``."""
        try:
            return self._products.read(input_dir)
        except (OSError, RuntimeError, ValueError) as exc:
            logger.warning("Could not read the metadata of %s: %s", input_dir, exc)
            return {}

    def fields(self, input_dir: Path, section: str) -> dict[str, Any]:
        """See ``ProductFacts.fields``."""
        if section == "metadata":
            return self.metadata(input_dir)
        try:
            if section == "datapackage":
                return self._products.read_datapackage_fields(input_dir)
            return self._yolo.read_data_yaml_fields(input_dir)
        except (OSError, RuntimeError, ValueError) as exc:
            logger.warning("Could not read the %s of %s: %s", section, input_dir, exc)
            return {}

    def counts(self, input_dir: Path, product_type: str) -> dict[str, int]:
        """See ``ProductFacts.counts``: the rows of the tables of a Camtrap DP, the images of each split of a YOLO dataset."""
        if product_type == YOLO:
            splits = self.fields(input_dir, "data_yaml").get("split_image_counts") or {}
            return {f"{split} images": number for split, number in splits.items()}
        if product_type != CAMTRAPDP:
            return {}
        counts = {}
        for name, filename in _TABLES.items():
            try:
                with (input_dir / filename).open(newline="", encoding="utf-8-sig") as table:
                    rows = csv.reader(table)
                    next(rows, None)  # the header
                    counts[name] = sum(1 for row in rows if row)
            except (OSError, UnicodeDecodeError, csv.Error) as exc:
                logger.warning("Could not count %s of %s: %s", name, input_dir, exc)
        return counts
