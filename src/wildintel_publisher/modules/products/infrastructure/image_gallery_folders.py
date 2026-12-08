"""GalleryFolders on disk (see image_gallery_adapter)."""
from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any

import yaml

from wildintel_publisher.modules.products.domain.ports import GalleryFolders
from wildintel_publisher.modules.products.infrastructure import yolo_archives
from wildintel_publisher.modules.products.infrastructure.image_gallery_adapter import (
    GALLERY_YAML_FILENAME,
    IMAGES_DIRNAME,
    gallery_images,
    has_gps,
    images_root,
    read_gallery_card,
)
from wildintel_publisher.shared.errors import InvalidProduct


def gallery_folder(extracted: Path) -> Path:
    """The folder of the gallery inside an extracted zip: its root, or the only folder it holds.

    Args:
        extracted: Where the zip was extracted.

    Returns:
        The folder with the images.

    Raises:
        InvalidProduct: there are no images.
    """
    entries = [p for p in extracted.iterdir() if p.name != "__MACOSX" and not p.name.startswith(".")]
    if len(entries) == 1 and entries[0].is_dir() and entries[0].name != IMAGES_DIRNAME:
        extracted = entries[0]
    if not gallery_images(extracted):
        raise InvalidProduct("The zip has no images.")
    return extracted


def _link(source: Path, target: Path) -> None:
    """Links a file into a folder just made, or copies it where a link can't be made, as to another disk.

    Args:
        source: The file.
        target: Where, with nothing there yet.
    """
    try:
        os.link(source, target)
    except OSError:
        shutil.copy2(source, target)


class DiskGalleryFolders(GalleryFolders):
    """``GalleryFolders`` on disk."""

    def extract_source(self, source: str, target: Path) -> Path:
        """See ``GalleryFolders.extract_source``."""
        return yolo_archives.extract_source(source, target, find=gallery_folder)

    def create_working_copy(self, source: Path, target: Path) -> Path:
        """See ``GalleryFolders.create_working_copy``."""
        if not source.is_dir():
            raise InvalidProduct(f"{source} does not exist or is not a folder.")
        if target.resolve().is_relative_to(source.resolve()):
            raise InvalidProduct(f"{source} holds the application's own sessions: choose the folder of the images.")
        images = gallery_images(source)
        if not images:
            raise InvalidProduct(f"{source} has no images.")
        if (source / GALLERY_YAML_FILENAME).is_file():
            read_gallery_card(source)  # says what is wrong with it before anything is made
        shutil.rmtree(target, ignore_errors=True)  # only links and copies of an earlier attempt
        target.mkdir(parents=True)
        # A copy, as the editor writes it; the images, which nothing writes, are linked.
        if (source / GALLERY_YAML_FILENAME).is_file():
            shutil.copyfile(source / GALLERY_YAML_FILENAME, target / GALLERY_YAML_FILENAME)
        else:
            (target / GALLERY_YAML_FILENAME).write_text("{}\n", encoding="utf-8")
        root = images_root(source)
        for image in images:
            destination = target / IMAGES_DIRNAME / image.relative_to(root)
            destination.parent.mkdir(parents=True, exist_ok=True)
            _link(image, destination)
        return target

    def read_card(self, directory: Path) -> dict[str, Any]:
        """See ``GalleryFolders.read_card``."""
        return read_gallery_card(directory).model_dump()

    def write_card(self, directory: Path, card: Any) -> None:
        """See ``GalleryFolders.write_card``."""
        kept = {key: value for key, value in card.model_dump(exclude_none=True).items() if value not in ("", [], {})}
        (directory / GALLERY_YAML_FILENAME).write_text(
            yaml.safe_dump(kept, sort_keys=False, allow_unicode=True), encoding="utf-8",
        )

    def summary(self, directory: Path) -> dict[str, int]:
        """See ``GalleryFolders.summary``."""
        images = gallery_images(directory)
        return {
            "count": len(images), "size": sum(p.stat().st_size for p in images), "with_gps": sum(map(has_gps, images)),
        }
