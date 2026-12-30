"""The adapter of an image gallery: a folder with gallery.yaml and images, and nothing said about what is in them. See
``ProductAdapter``.

The images are those of ``images/`` or, in a folder without it, every image in the folder; they are published as they are,
under ``images/``.
"""
from __future__ import annotations

import hashlib
import shutil
import tempfile
import zipfile
from pathlib import Path
from typing import Optional

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from wildintel_publisher.modules.products.infrastructure.card_yaml import load_card_yaml, refuse_credentials, spdx_identifier
from wildintel_publisher.shared import output
from wildintel_publisher.modules.products.domain.hub import hub_license
from wildintel_publisher.modules.products.domain.ports import ProductAdapter
from wildintel_publisher.modules.products.infrastructure import image_gallery_documentation as documentation, product
from wildintel_publisher.modules.products.infrastructure.image_gallery_documentation import Acquisition, Privacy, Thumbnails, has_gps
from wildintel_publisher.modules.products.infrastructure.yolo_documentation import Contact, Grant, Publication, Text
from wildintel_publisher.shared.keywords import normalize_keywords
from wildintel_publisher.shared.archives import member_path
from wildintel_publisher.shared.errors import InvalidProduct


GALLERY_YAML_FILENAME = "gallery.yaml"
IMAGES_DIRNAME = "images"
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".gif", ".bmp"}
# Most files Hugging Face Hub takes in one folder.
MAX_FILES_PER_FOLDER = 10_000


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
    # Data of the record in the repositories: three letters ISO 639-3, the grants of the funders and who is to be credited.
    language: Text = None
    metadata_license: Text = None
    credit: Text = None
    grants: list[Grant] = Field(default_factory=list)
    # What Zenodo shows beyond the above: words to find it by, who answers, who else took part and the works it is related to.
    keywords: list[str] = Field(default_factory=list)
    contact: Contact | None = None
    contributors: list[product.ProductContributor] = Field(default_factory=list)
    related_publications: list[Publication] = Field(default_factory=list)
    related_works: list[product.ProductRelatedWork] = Field(default_factory=list)
    # How the images were obtained, chosen and treated; all optional, and written to methodology.md only if given.
    acquisition: Acquisition | None = None
    selection: Text = None
    processing: Text = None
    privacy: Privacy | None = None
    ethics: Text = None
    # A small copy of each image under thumbnails/, if asked for.
    thumbnails: Thumbnails | None = None

    @field_validator("license")
    @classmethod
    def _an_identifier(cls, value: str | None) -> str | None:
        """See ``spdx_identifier``."""
        return spdx_identifier(value)

    @field_validator("keywords", mode="before")
    @classmethod
    def _keywords_as_a_list(cls, value: object) -> list[str]:
        """Takes a list, or words separated by commas."""
        return normalize_keywords(value)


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
        return GalleryCard.model_validate(load_card_yaml(path.read_text(encoding="utf-8")) or {})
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


def _move_in_catalog(catalog: Path, before: list[str], moved: dict[str, str]) -> None:
    """Makes the rows of a catalog name the images where they are now.

    Args:
        catalog: The catalog of the export, if there is one.
        before: The images, under ``images/``, before they were moved.
        moved: Where each one went.
    """
    if not moved or not catalog.is_file():
        return
    rows = documentation.read_catalog(catalog)
    matched, _ = documentation.match_rows(rows, before)
    for name, row in matched.items():
        row["filename"] = moved.get(name, name)
    catalog.write_text(documentation.catalog_input_csv(rows), encoding="utf-8")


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
    before = [p.relative_to(images).as_posix() for p in gallery_images(export_dir)]
    moved: dict[str, str] = {}
    for folder in [images, *sorted(p for p in images.rglob("*") if p.is_dir())]:
        files = [p for p in folder.iterdir() if p.is_file()]
        if len(files) <= max_files:
            continue
        for path in files:
            bucket = folder / hashlib.sha1(path.name.encode()).hexdigest()[:2]
            bucket.mkdir(exist_ok=True)
            path.rename(bucket / path.name)
            moved[path.relative_to(images).as_posix()] = (bucket / path.name).relative_to(images).as_posix()
        sharded.append(folder.relative_to(export_dir).as_posix())
    _move_in_catalog(export_dir / documentation.CATALOG_INPUT_FILENAME, before, moved)
    return sharded


def refuse_links_out(directory: Path) -> None:
    """A link is followed when a gallery is published, so one may only point inside what is published.

    Args:
        directory: The folder of the gallery.

    Raises:
        InvalidProduct: a link points anywhere else, as at a private file of this computer.
    """
    root = images_root(directory)
    if root != directory and root.is_symlink() and not root.resolve().is_relative_to(directory.resolve()):
        raise InvalidProduct(f"{IMAGES_DIRNAME}/ is a link to a folder outside the gallery: put the folder itself there.")
    files = [directory / name for name in (GALLERY_YAML_FILENAME, documentation.CATALOG_INPUT_FILENAME)]
    allowed = [root.resolve(), *(path.resolve() for path in files if not path.is_symlink())]
    for path in (*files, root, *root.rglob("*")):
        if path.is_symlink() and not any(path.resolve().is_relative_to(a) for a in allowed):
            raise InvalidProduct(
                f"{path.relative_to(directory)} is a link to something that is not published: put the file itself there.",
            )


def _published_files(directory: Path) -> list[tuple[Path, str]]:
    """The files of a gallery that are published, each with its name in the publication.

    Args:
        directory: The folder of the gallery.

    Returns:
        gallery.yaml, catalog.csv if there is one, and the images, under ``images/``.
    """
    root = images_root(directory)
    found = [
        (path, name) for name in (GALLERY_YAML_FILENAME, documentation.CATALOG_INPUT_FILENAME)
        if (path := directory / name).is_file()
    ]
    return found + [(p, f"{IMAGES_DIRNAME}/{p.relative_to(root).as_posix()}") for p in gallery_images(directory)]


def _refuse_position(path: Path, name: str) -> None:
    """Stops a publication that says it removes the positions, if one of its images may still have one.

    Args:
        path: The image of the publication.
        name: What it is called for the author.

    Raises:
        InvalidProduct: it has a position, or cannot be read so that it is not known.
    """
    found = documentation.inspect_image(path)
    if found.get("error"):
        raise InvalidProduct(f"{name} cannot be read, so it is not known whether it has a GPS position to remove.")
    if found["has_gps"]:
        raise InvalidProduct(f"The GPS position of {name} cannot be removed: take it out of the file, or leave the image out.")


def _write_published(source: Path, destination: Path, card: "GalleryCard") -> None:
    """Copies a file of the gallery into the publication; the catalog goes with its coordinates as the privacy section says.

    Args:
        source: The file of the author.
        destination: Where it goes.
        card: What ``gallery.yaml`` says.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.name == documentation.CATALOG_INPUT_FILENAME and source.parent.joinpath(GALLERY_YAML_FILENAME).exists():
        destination.write_text(documentation.published_catalog(source, card.privacy), encoding="utf-8")
    else:
        shutil.copy2(source, destination)


class ImageGalleryAdapter(ProductAdapter):
    """``ProductAdapter`` of an image gallery, whose record always holds the images."""
    product_type = product.IMAGE_GALLERY
    always_mirror = True

    @staticmethod
    def _read_catalog(directory: Path) -> list[dict[str, str]]:
        """The rows of catalog.csv, if there is one.

        Args:
            directory: The folder of the gallery.

        Returns:
            The rows; none without a catalog.
        """
        path = directory / documentation.CATALOG_INPUT_FILENAME
        return documentation.read_catalog(path) if path.is_file() else []

    def validate(self, input_dir: Path) -> None:
        """See ``ProductAdapter.validate``."""
        refuse_links_out(input_dir)
        refuse_credentials(input_dir / GALLERY_YAML_FILENAME, input_dir / documentation.CATALOG_INPUT_FILENAME)
        read_gallery_card(input_dir)
        self._read_catalog(input_dir)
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
            "language": card.language,
            "grants": [g.model_dump(exclude_none=True) for g in card.grants],
            "keywords": card.keywords,
            "contact": [{"name": card.contact.name}] if card.contact and card.contact.name else [],
            "contributors": [c.model_dump(exclude_none=True) for c in card.contributors],
            "references": [p.model_dump(exclude_none=True) for p in card.related_publications],
            "related_works": [w.model_dump(exclude_none=True) for w in card.related_works],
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

        Only gallery.yaml, catalog.csv and the images are taken.
        """
        self.validate(input_dir)
        metadata = self.extract_metadata(input_dir)
        missing = [name for name in ("title", "description", "license", "authors") if not metadata.get(name)]
        if missing:
            raise InvalidProduct(f"{input_dir / GALLERY_YAML_FILENAME} lacks {', '.join(missing)}: a published gallery needs them.")
        self._read_catalog(input_dir)
        card = read_gallery_card(input_dir)
        for source, name in _published_files(input_dir):
            _write_published(source, output_dir / name, card)
        if card.privacy and card.privacy.strip_gps:
            # On the copies in the publication: the images of the author are not changed.
            removed = sum(documentation.strip_gps(p) for p in gallery_images(output_dir))
            output.say(f"  Removed the GPS position of {removed} image(s).")
        if card.thumbnails:
            root = images_root(output_dir)
            made = self._write_thumbnails([(p.relative_to(root).as_posix(), p) for p in gallery_images(output_dir)], output_dir / documentation.THUMBNAILS_DIRNAME, card.thumbnails.size)
            output.say(f"  Made {made} thumbnail(s) of at most {card.thumbnails.size} pixels.")
        published = gallery_images(output_dir if (output_dir / IMAGES_DIRNAME).is_dir() else input_dir)
        if card.privacy and card.privacy.strip_gps:
            for path in published:
                _refuse_position(path, path.name)
        if card.privacy and card.privacy.coordinates in ("generalized", "omitted"):
            unread = [p.name for p in published if documentation.inspect_image(p).get("error")]
            if unread:
                raise InvalidProduct(
                    f"privacy.coordinates is {card.privacy.coordinates} but {len(unread)} image(s) cannot be read, so it is not "
                    f"known whether they carry their exact position: {', '.join(unread[:5])}",
                )
        located = sum(has_gps(p) for p in published)
        if located:
            if card.privacy and card.privacy.coordinates in ("generalized", "omitted"):
                raise InvalidProduct(
                    f"privacy.coordinates is {card.privacy.coordinates} but {located} image(s) still carry their exact position: "
                    "set privacy.strip_gps to remove it, or say the coordinates are exact.",
                )
            output.say(f"[yellow]⚠[/yellow] {located} image(s) say where they were taken (GPS in their EXIF or XMP).")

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

    @staticmethod
    def _write_thumbnails(images: list[tuple[str, Path]], folder: Path, size: int) -> int:
        """Writes the thumbnails of the images.

        Args:
            images: Each image's path under ``images/`` and its file.
            folder: Where they go.
            size: The longest side.

        Returns:
            How many were made.
        """
        names = documentation.thumbnail_names([relative for relative, _ in images])
        return sum(documentation.make_thumbnail(path, folder / names[relative], size) for relative, path in images)

    def bundle_local_zip(self, input_dir: Path, output_dir: Path, zip_path: Path, *, embed_images: bool) -> None:
        """See ``ProductAdapter.bundle_local_zip``."""
        card = read_gallery_card(input_dir) if (input_dir / GALLERY_YAML_FILENAME).is_file() else GalleryCard()
        strip = bool(card.privacy and card.privacy.strip_gps)
        with zipfile.ZipFile(zip_path, "w") as zf, tempfile.TemporaryDirectory() as scratch:
            for source, name in _published_files(input_dir):
                if strip and source.suffix.lower() in IMAGE_SUFFIXES:
                    # The zip holds copies without the position; the images of the author are not changed.
                    copy = Path(scratch) / source.name
                    shutil.copy2(source, copy)
                    documentation.strip_gps(copy)
                    _refuse_position(copy, source.name)
                    source = copy
                elif source.name == documentation.CATALOG_INPUT_FILENAME:
                    copy = Path(scratch) / source.name
                    _write_published(source, copy, card)
                    source = copy
                zf.write(source, name)
            if card.thumbnails:
                root = images_root(input_dir)
                images = [(p.relative_to(root).as_posix(), p) for p in gallery_images(input_dir)]
                folder = Path(scratch) / documentation.THUMBNAILS_DIRNAME
                self._write_thumbnails(images, folder, card.thumbnails.size)
                for path in sorted(p for p in folder.rglob("*") if p.is_file()):
                    zf.write(path, f"{documentation.THUMBNAILS_DIRNAME}/{path.relative_to(folder).as_posix()}")

    def write_documentation(self, output_dir: Path, folder: str = "") -> list[str]:
        """See ``ProductAdapter.write_documentation``: the catalog, the metadata, the dictionary, the quality report and the methodology.

        They are written from the images, gallery.yaml and catalog.csv, and the images are only read. Without a catalog the files
        still say what the images say of themselves; the methodology is made only if gallery.yaml has something for it.
        """
        card = read_gallery_card(output_dir) if (output_dir / GALLERY_YAML_FILENAME).is_file() else GalleryCard()
        root = images_root(output_dir)
        images = [(p.relative_to(root).as_posix(), p) for p in gallery_images(output_dir)]
        # The documents never say more of the positions than the privacy section lets the catalog say.
        with tempfile.TemporaryDirectory() as scratch:
            catalog = output_dir / documentation.CATALOG_INPUT_FILENAME
            rows: list[dict[str, str]] = []
            if catalog.is_file():
                safe = Path(scratch) / documentation.CATALOG_INPUT_FILENAME
                safe.write_text(documentation.published_catalog(catalog, card.privacy), encoding="utf-8")
                rows = documentation.read_catalog(safe)
        entries, used, lost = documentation.build_catalog(images, rows)
        filled = {c: sum(1 for e in entries if e.get(c)) for c in used}
        for problem in documentation.coherence_problems(card, entries, used, lost):
            output.say(f"[yellow]⚠[/yellow] {problem}")
        authors = [a.model_dump(exclude_none=True) for a in card.authors]
        texts = {
            documentation.IMAGE_CATALOG_FILENAME: documentation.catalog_csv(entries, used),
            documentation.GALLERY_METADATA_FILENAME: documentation.build_gallery_metadata(card, authors, entries, used),
            documentation.DATA_DICTIONARY_FILENAME: documentation.render_data_dictionary(used, filled, len(entries)),
            documentation.QUALITY_REPORT_FILENAME: documentation.render_quality_report(card, entries, used, lost),
            documentation.METHODOLOGY_FILENAME: documentation.render_methodology(card),
        }
        target = output_dir / folder if folder else output_dir
        target.mkdir(parents=True, exist_ok=True)
        written = []
        for name in documentation.filenames(card):
            if name == documentation.CONTACT_SHEET_FILENAME:
                if not documentation.contact_sheet([p for _, p in images], target / name):
                    continue
            else:
                (target / name).write_text(texts[name] or "", encoding="utf-8")
            written.append(name)
        return written

    def source_checks(self) -> list[dict]:
        """See ``ProductAdapter.source_checks``: what the images, the catalog and the card must agree on."""
        return [
            {"id": check, "label": label, "description": description, "unit": {"one": unit[0], "many": unit[1]}, "default": default}
            for check, (label, description, unit, default) in documentation.SOURCE_CHECKS.items()
        ]

    def run_source_checks(self, input_dir: Path, checks: list[str]) -> list[dict]:
        """See ``ProductAdapter.run_source_checks``: the images are read, and not modified."""
        self.validate(input_dir)
        card = read_gallery_card(input_dir) if (input_dir / GALLERY_YAML_FILENAME).is_file() else GalleryCard()
        root = images_root(input_dir)
        images = [(p.relative_to(root).as_posix(), p) for p in gallery_images(input_dir)]
        entries, used, lost = documentation.build_catalog(images, self._read_catalog(input_dir))
        failures = documentation.coherence_failures(card, entries, used, lost)
        results = []
        for check in checks:
            if check not in documentation.SOURCE_CHECKS:
                continue
            label, _, unit, _ = documentation.SOURCE_CHECKS[check]
            found = failures[check]
            results.append({
                "check": check, "label": label, "ok": not found, "total": len(found), "failures": found[:200], "truncated": len(found) > 200,
                "message": "Passed." if not found else f"{len(found)} {unit[0] if len(found) == 1 else unit[1]} fail it.",
                "failure_message": "What fails it, and where.",
            })
        return results

    def completeness_data(self, input_dir: Path) -> dict:
        """See ``ProductAdapter.completeness_data``: the card and, under ``catalog``, how many images each column describes."""
        card = read_gallery_card(input_dir)
        rows = self._read_catalog(input_dir)
        catalog: dict[str, int] = {"rows": len(rows)}
        for column in documentation.USER_COLUMNS:
            if column != "filename" and (count := sum(1 for row in rows if row.get(column))):
                catalog[column] = count
        # How many images the license of the catalog differs on is not asked: only that some say their own.
        data = card.model_dump(exclude_none=True)
        return {**self.extract_metadata(input_dir), **{k: v for k, v in data.items() if v not in ("", [], {})}, "catalog": catalog}

    def record_summary(self, output_dir: Path) -> str:
        """See ``ProductAdapter.record_summary``: the documents beside the README, as HTML."""
        documents = [n for n in sorted(documentation.DOCUMENTATION_FILENAMES) if (output_dir / n).is_file()]
        if not documents:
            return ""
        return "<h3>Documentation</h3><p>Beside the README: " + ", ".join(f"<code>{n}</code>" for n in documents) + ".</p>"

    def readme_context(self, output_dir: Path) -> dict:
        """See ``ProductAdapter.readme_context``.

        A record holds the images in its zip, so they are then counted there.
        """
        card = read_gallery_card(output_dir) if (output_dir / GALLERY_YAML_FILENAME).is_file() else GalleryCard()
        count = len(gallery_images(output_dir)) if (output_dir / IMAGES_DIRNAME).is_dir() else 0
        if not count:
            for zip_path in output_dir.glob("*.zip"):
                with zipfile.ZipFile(zip_path) as zf:
                    count += sum(n.startswith(f"{IMAGES_DIRNAME}/") and Path(n).suffix.lower() in IMAGE_SUFFIXES for n in zf.namelist())
        sizes = [(1_000, "n<1K"), (10_000, "1K<n<10K"), (100_000, "10K<n<100K"), (1_000_000, "100K<n<1M")]
        return {
            "image_count": count, "hub_license": hub_license(card.license or ""),
            "size_category": next((name for limit, name in sizes if count < limit), "n>1M"),
            "documentation_files": documentation.filenames(card),
            "has_catalog": (output_dir / documentation.CATALOG_INPUT_FILENAME).is_file(),
            "grants": [g.model_dump(exclude_none=True) for g in card.grants],
        }
