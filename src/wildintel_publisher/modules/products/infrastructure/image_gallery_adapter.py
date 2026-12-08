"""The adapter of an image gallery: a folder with gallery.yaml and images, and nothing said about what is in them. See
``ProductAdapter``.

The images are those of ``images/`` or, in a folder without it, every image in the folder; they are published as they are,
under ``images/``.
"""
from __future__ import annotations

import hashlib
import shutil
import zipfile
from pathlib import Path
from typing import Optional

import yaml
from PIL import Image
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from rich.console import Console

from wildintel_publisher.modules.products.domain.hub import hub_license
from wildintel_publisher.modules.products.domain.ports import ProductAdapter
from wildintel_publisher.modules.products.infrastructure import product
from wildintel_publisher.shared.archives import member_path
from wildintel_publisher.shared.errors import InvalidProduct

console = Console()

GALLERY_YAML_FILENAME = "gallery.yaml"
IMAGES_DIRNAME = "images"
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".gif", ".bmp"}
# Most files Hugging Face Hub takes in one folder.
MAX_FILES_PER_FOLDER = 10_000
_GPS_IFD = 0x8825


class GalleryCard(BaseModel):
    """What gallery.yaml says. All optional here: what publishing needs is asked of the user if missing.

    A key it does not know is refused, so that a misspelt one is not silently left out of the publication.
    """

    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)

    title: str | None = None
    description: str | None = None
    version: str | None = None
    license: str | None = None
    authors: list[product.ProductAuthor] = Field(default_factory=list)
    publisher: product.ProductPublisher | None = None
    copyright_holders: list[str] = Field(default_factory=list)


def read_gallery_card(directory: Path) -> GalleryCard:
    """Reads gallery.yaml.

    Args:
        directory: The folder of the gallery.

    Returns:
        What it says.

    Raises:
        InvalidProduct: there is none, it is not YAML, or something in it is not valid.
    """
    path = directory / GALLERY_YAML_FILENAME
    if not path.is_file():
        raise InvalidProduct(f"{directory} has no {GALLERY_YAML_FILENAME}, which describes the gallery.")
    try:
        return GalleryCard.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})
    except (OSError, yaml.YAMLError, ValidationError) as exc:
        raise InvalidProduct(f"{path} is not valid: {exc}") from exc


def images_root(directory: Path) -> Path:
    """Where the images of a gallery are.

    Args:
        directory: The folder of the gallery.

    Returns:
        ``images/`` if there is one, else the folder itself.
    """
    images = directory / IMAGES_DIRNAME
    return images if images.is_dir() else directory


def gallery_images(directory: Path) -> list[Path]:
    """The images of a gallery. Hidden files and folders, and what macOS adds to a zip, are not.

    Args:
        directory: The folder of the gallery.

    Returns:
        Them, in order.
    """
    root = images_root(directory)
    return sorted(
        path for path in root.rglob("*")
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
        and not any(part.startswith(".") or part == "__MACOSX" for part in path.relative_to(root).parts)
    )


def has_gps(path: Path) -> bool:
    """Whether an image says where it was taken.

    Args:
        path: The image.

    Returns:
        True if its EXIF holds a position; False too if it cannot be read.
    """
    try:
        with Image.open(path) as image:
            return bool(image.getexif().get_ifd(_GPS_IFD))
    except Exception:  # not an image Pillow reads: nothing can be said of it
        return False


def shard_large_folders(export_dir: Path, *, max_files: int = MAX_FILES_PER_FOLDER) -> list[str]:
    """Spreads, for the Hub, the images of a folder with too many of them over folders named by a hash.

    Args:
        export_dir: The folder of the export.
        max_files: Most files of one folder.

    Returns:
        The folders spread, from the export.
    """
    images = export_dir / IMAGES_DIRNAME
    if not images.is_dir():
        return []
    sharded = []
    for folder in [images, *sorted(p for p in images.rglob("*") if p.is_dir())]:
        files = [p for p in folder.iterdir() if p.is_file()]
        if len(files) <= max_files:
            continue
        for path in files:
            bucket = folder / hashlib.sha1(path.name.encode()).hexdigest()[:2]
            bucket.mkdir(exist_ok=True)
            path.rename(bucket / path.name)
        sharded.append(folder.relative_to(export_dir).as_posix())
    return sharded


def _published_files(directory: Path) -> list[tuple[Path, str]]:
    """The files of a gallery that are published, each with its name in the publication.

    Args:
        directory: The folder of the gallery.

    Returns:
        gallery.yaml and the images, under ``images/``.
    """
    card = directory / GALLERY_YAML_FILENAME
    root = images_root(directory)
    found = [(card, GALLERY_YAML_FILENAME)] if card.is_file() else []
    return found + [(p, f"{IMAGES_DIRNAME}/{p.relative_to(root).as_posix()}") for p in gallery_images(directory)]


class ImageGalleryAdapter(ProductAdapter):
    """``ProductAdapter`` of an image gallery, whose record always holds the images."""
    product_type = product.IMAGE_GALLERY
    always_mirror = True

    def validate(self, input_dir: Path) -> None:
        """See ``ProductAdapter.validate``."""
        read_gallery_card(input_dir)
        if not gallery_images(input_dir):
            raise InvalidProduct(f"{input_dir} has no images.")

    def extract_metadata(self, input_dir: Path) -> dict:
        """See ``ProductAdapter.extract_metadata``."""
        card = read_gallery_card(input_dir)
        license_info = None
        if card.license:
            license_info = {
                "id": card.license, "name": card.license, "url": f"https://spdx.org/licenses/{card.license}.html",
            }
        return {
            "title": card.title,
            "description": card.description,
            "version": card.version,
            "license": license_info,
            "authors": [author.model_dump(exclude_none=True) for author in card.authors],
            "publisher": card.publisher.model_dump(exclude_none=True) if card.publisher else None,
            "copyright_holders": card.copyright_holders,
            "homepage": None,
        }

    def checkout_release(self, input_dir: Path, *, version: Optional[str]) -> Optional[str]:
        """See ``ProductAdapter.checkout_release``."""
        return None

    def prepare(
        self, input_dir: Path, output_dir: Path, *, mirror: bool, image_timeout: int,
        media_dir: Optional[Path] = None, media_cache_dir: Optional[Path] = None,
    ) -> None:
        """See ``ProductAdapter.prepare``.

        Only gallery.yaml and the images are taken.
        """
        self.validate(input_dir)
        for source, name in _published_files(input_dir):
            destination = output_dir / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)
        located = sum(has_gps(p) for p in gallery_images(input_dir))
        if located:
            console.print(f"[yellow]⚠[/yellow] {located} image(s) say where they were taken (GPS in their EXIF).")

    def anonymize_coordinates(self, input_dir: Path, *, decimals: int) -> None:
        """See ``ProductAdapter.anonymize_coordinates``."""
        pass  # a gallery has no tables of coordinates

    def randomize_media_ids(self, input_dir: Path, *, domain: str = "localhost") -> None:
        """See ``ProductAdapter.randomize_media_ids``."""
        pass  # a gallery has no media table

    def extract_core_files(self, output_dir: Path, target_dir: Path) -> None:
        """See ``ProductAdapter.extract_core_files``.

        From a self-contained export, the usual one, they are taken out of its zip.
        """
        target_dir.mkdir(parents=True, exist_ok=True)
        if (output_dir / IMAGES_DIRNAME).is_dir():
            for source, name in _published_files(output_dir):
                destination = target_dir / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)
            return
        for zip_path in sorted(output_dir.glob("*.zip")):
            with zipfile.ZipFile(zip_path) as zf:
                for member in zf.infolist():
                    if member.is_dir():
                        continue
                    destination = member_path(target_dir, member.filename)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(member) as source_file, destination.open("wb") as target_file:
                        shutil.copyfileobj(source_file, target_file)

    def link_media_to_hfh(self, output_dir: Path, hfh_repo_id: str) -> int:
        """See ``ProductAdapter.link_media_to_hfh``."""
        return 0  # a gallery has no table pointing to its images

    def bundle_local_zip(self, input_dir: Path, output_dir: Path, zip_path: Path, *, embed_images: bool) -> None:
        """See ``ProductAdapter.bundle_local_zip``."""
        with zipfile.ZipFile(zip_path, "w") as zf:
            for source, name in _published_files(input_dir):
                zf.write(source, name)

    def readme_context(self, output_dir: Path) -> dict:
        """See ``ProductAdapter.readme_context``.

        A record holds the images in its zip, so they are then counted there.
        """
        card = read_gallery_card(output_dir) if (output_dir / GALLERY_YAML_FILENAME).is_file() else GalleryCard()
        count = len(gallery_images(output_dir)) if (output_dir / IMAGES_DIRNAME).is_dir() else 0
        if not count:
            for zip_path in output_dir.glob("*.zip"):
                with zipfile.ZipFile(zip_path) as zf:
                    count += sum(Path(n).suffix.lower() in IMAGE_SUFFIXES for n in zf.namelist())
        sizes = [(1_000, "n<1K"), (10_000, "1K<n<10K"), (100_000, "10K<n<100K"), (1_000_000, "100K<n<1M")]
        return {
            "image_count": count, "hub_license": hub_license(card.license or ""),
            "size_category": next((name for limit, name in sizes if count < limit), "n>1M"),
        }
