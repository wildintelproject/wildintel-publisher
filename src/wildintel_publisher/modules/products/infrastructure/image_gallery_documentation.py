"""The documentation of an image gallery: the optional sections ``gallery.yaml`` may give, the optional ``catalog.csv`` with data about
each image, and the files written from them and from the images.

A gallery carries no annotations (boxes) and no observation events. What the catalog may say of an image is descriptive: a title,
a caption, the species and tags that tell what it shows, when and where it was taken, who took it. Nothing is invented: a column
the authors did not give is not written, and a document with nothing to say is not made. What the images say of themselves (format,
size, resolution, checksum, whether they carry a GPS position) is computed and always written.

The record of Zenodo or B2SHARE keeps loose files, no folders, so these live beside the README; Hugging Face Hub keeps them in
``documentation/``.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Literal, Optional

from PIL import Image, ImageOps, JpegImagePlugin
from pydantic import BaseModel, ConfigDict, Field, model_validator

from wildintel_publisher.modules.products.infrastructure.yolo_documentation import Text, TextList
from wildintel_publisher.shared.errors import InvalidProduct

CONTACT_SHEET_FILENAME = "preview_contact_sheet.jpg"
CATALOG_INPUT_FILENAME = "catalog.csv"
IMAGE_CATALOG_FILENAME = "image_catalog.csv"
GALLERY_METADATA_FILENAME = "gallery_metadata.json"
DATA_DICTIONARY_FILENAME = "data_dictionary.md"
QUALITY_REPORT_FILENAME = "quality_report.md"
METHODOLOGY_FILENAME = "methodology.md"
DOCUMENTATION_FILENAMES = frozenset({
    IMAGE_CATALOG_FILENAME, GALLERY_METADATA_FILENAME, DATA_DICTIONARY_FILENAME, QUALITY_REPORT_FILENAME, METHODOLOGY_FILENAME,
    CONTACT_SHEET_FILENAME,
})
SCHEMA_VERSION = "1.0"
# How many examples of a problem the quality report lists.
MAX_EXAMPLES = 10

# What the authors may say of each image (the first, ``filename``, is how a row is matched to its image). What the images say of
# themselves is computed and is not here.
USER_COLUMNS: dict[str, str] = {
    "filename": "Path of the image under images/ (or just its name, if it is the only one with it). Required.",
    "image_id": "Stable identifier of the image. If not given, image_000001, image_000002… in the order of the paths.",
    "title": "Short title.",
    "caption": "What the image shows, in a sentence.",
    "alt_text": "Text for those who cannot see the image.",
    "species": "Common name of the species it shows.",
    "scientific_name": "Scientific name of the species.",
    "tags": "Words that describe it, separated by semicolons.",
    "captured_at": "When it was taken, ISO 8601 (2026-10-14T20:15:32Z).",
    "timezone": "Time zone of captured_at, if it has no offset (Europe/Madrid).",
    "location": "Where it was taken, in words, at the level you want to publish.",
    "location_id": "Identifier of the place; that of Camtrap DP if the images come from camera traps.",
    "deployment_id": "Identifier of the deployment; that of Camtrap DP if the images come from camera traps.",
    "camera_id": "Identifier of the camera.",
    "latitude": "Decimal degrees. See privacy.coordinates in gallery.yaml.",
    "longitude": "Decimal degrees. See privacy.coordinates in gallery.yaml.",
    "creator": "Who made the image (the photographer or the artist). Not the same as credit.",
    "source": "Where it comes from: the address or the name of the collection or the person who gave it.",
    "credit": "How it must be credited when it is used.",
    "copyright_holder": "Who holds the rights to the image.",
    "license": "License of this image, an SPDX identifier, if it is not the one of the gallery.",
    "taxon_id": "Identifier of the taxon it shows (a scientific name, or an identifier of GBIF or Catalogue of Life).",
    "camera_make": "Make of the camera, if you want to say it (the EXIF data of the file is not copied).",
    "camera_model": "Model of the camera.",
}
# What is computed from each image.
COMPUTED_COLUMNS: dict[str, str] = {
    "file_format": "Format of the file (JPEG, PNG…), read from the image.",
    "mime_type": "Media type of the file (image/jpeg…).",
    "file_size_bytes": "Size of the file in bytes.",
    "width": "Width in pixels.",
    "height": "Height in pixels.",
    "has_gps": "Whether the EXIF data of the file holds a GPS position (true or false).",
    "checksum_sha256": "SHA-256 of the file.",
}
_GPS_IFD = 0x8825
_XMP_TAG = 700  # where a TIFF keeps its XMP


class Acquisition(BaseModel):
    """How and when the images were obtained."""

    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)

    method: Text = None
    devices: TextList = Field(default_factory=list)
    protocol: Text = None
    period_start: Text = None
    period_end: Text = None
    area: Text = None

    @model_validator(mode="after")
    def _end_not_before_start(self) -> "Acquisition":
        """The end does not come before the start (ISO dates read in order as text)."""
        if self.period_start and self.period_end and self.period_end < self.period_start:
            raise ValueError("the end of the period is before its start")
        return self


class Privacy(BaseModel):
    """What was done about the positions the images and the catalog may hold."""

    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)

    coordinates: Optional[Literal["exact", "generalized", "omitted"]] = None
    # Whether the GPS position is removed from the EXIF data of the images in the publication (the files of the author are not changed).
    strip_gps: bool = False
    # How many decimals the coordinates of the catalog keep when they are ``generalized`` (2 is about a kilometre).
    coordinate_decimals: int = Field(default=2, ge=0, le=6)
    notes: Text = None


class Thumbnails(BaseModel):
    """A small copy of each image, under ``thumbnails/``, so that a viewer need not download the images to see them."""

    model_config = ConfigDict(extra="forbid")

    # The longest side, in pixels.
    size: int = Field(default=256, ge=32, le=1024)


THUMBNAILS_DIRNAME = "thumbnails"


def thumbnail_names(relatives: list[str]) -> dict[str, str]:
    """The name of the thumbnail of each image under ``thumbnails/``.

    It is the path of the image with ``.jpg``; two images that would share it (``a.png`` and ``a.jpg``) keep their own extension in it.

    Args:
        relatives: The paths of the images under ``images/``.

    Returns:
        The name of each, under ``thumbnails/``.

    Examples:
        >>> thumbnail_names(["night/b.png", "a.png", "a.jpg", "c.jpeg"])
        {'night/b.png': 'night/b.jpg', 'a.png': 'a.png.jpg', 'a.jpg': 'a.jpg.jpg', 'c.jpeg': 'c.jpg'}
    """
    stems = Counter(str(Path(p).with_suffix("")) for p in relatives)
    return {
        p: (str(Path(p).with_suffix(".jpg")) if stems[str(Path(p).with_suffix(""))] == 1 else f"{p}.jpg").replace("\\", "/")
        for p in relatives
    }


def make_thumbnail(source: Path, target: Path, size: int) -> bool:
    """Writes a JPEG of an image whose longest side is at most ``size``.

    A thumbnail carries no EXIF data, so it has no GPS position, and the orientation of the image is applied to it.

    Args:
        source: The image.
        target: The JPEG to write.
        size: The longest side, in pixels.

    Returns:
        Whether it was made; False if the image cannot be read.
    """
    try:
        with Image.open(source) as image:
            image.draft("RGB", (size * 2, size * 2))
            ImageOps.exif_transpose(image, in_place=True)
            if image.mode in ("RGBA", "LA", "P"):
                rgba = image.convert("RGBA")
                flat = Image.new("RGB", rgba.size, (255, 255, 255))
                flat.paste(rgba, mask=rgba.getchannel("A"))
            else:
                flat = image.convert("RGB")
            flat.thumbnail((size, size))
            target.parent.mkdir(parents=True, exist_ok=True)
            flat.save(target, "JPEG", quality=82, optimize=True)
    except Exception:  # noqa: BLE001 — what Pillow cannot read has no thumbnail, and is in the quality report
        return False
    return True


def _positioned(image: Image.Image) -> bool:
    """Whether an open image says where it was taken, in its EXIF or in its XMP.

    Args:
        image: The image.

    Returns:
        Whether it does.
    """
    xmp = (image.info.get("xmp"), image.info.get("XML:com.adobe.xmp"))
    return bool(image.getexif().get_ifd(_GPS_IFD)) or any(
        b"GPSLatitude" in (text.encode() if isinstance(text, str) else text) for text in xmp if text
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
            return _positioned(image)
    except Exception:  # not an image Pillow reads: nothing can be said of it
        return False


def strip_gps(path: Path) -> bool:
    """Removes the GPS position from the EXIF data of an image, in place.

    The rest of the EXIF data stays. A JPEG is saved with the quality it had, so that its pixels are not degraded further.

    Args:
        path: The image, a copy that may be changed.

    Returns:
        Whether it had a position and now has none; False if it had none or Pillow cannot write that format.
    """
    try:
        with Image.open(path) as image:
            if not _positioned(image):
                return False
            exif = image.getexif()
            if exif.get_ifd(_GPS_IFD):
                del exif[_GPS_IFD]
            image.load()
            kind = image.format
            # The XMP is not written back: it can say the position too.
            image.info.pop("xmp", None)
            image.info.pop("XML:com.adobe.xmp", None)
            if kind == "TIFF":
                # Its XMP is a tag of the file, which saving would carry over with the others.
                exif.pop(_XMP_TAG, None)
                getattr(image, "tag_v2").pop(_XMP_TAG, None)
            options: dict[str, Any] = {"exif": exif, "icc_profile": image.info.get("icc_profile")}
            if kind == "JPEG":
                options["quality"] = "keep"
            elif kind == "MPO":
                # The first picture, which is the photograph, as a plain JPEG of the same quality; the others go.
                kind = "JPEG"
                options.update(qtables=getattr(image, "quantization"), subsampling=JpegImagePlugin.get_sampling(image))
            elif kind not in ("PNG", "WEBP", "TIFF"):
                return False
            frames = getattr(image, "n_frames", 1) if kind != "JPEG" else 1
            saved: Image.Image = image
            if frames > 1:
                saved, more = _all_frames(image, frames, kind)
                options.update(more)
            saved.save(path, format=kind, **options)
    except Exception:  # noqa: BLE001 — a file that cannot be rewritten is left as it is, and the report says it still has a position
        return False
    return True


def _all_frames(image: Image.Image, frames: int, kind: str) -> tuple[Image.Image, dict[str, Any]]:
    """An image of several frames as copies held in memory, so that saving over its own file loses none.

    Args:
        image: The image, at any frame.
        frames: How many it has.
        kind: Its format.

    Returns:
        The first frame, and the options of ``Image.save`` that add the others and how long each is shown.
    """
    copies, durations = [], []
    for number in range(frames):
        image.seek(number)
        image.load()
        durations.append(image.info.get("duration", 0))
        copy = image.copy()
        copy.info.pop("xmp", None)
        copy.info.pop("XML:com.adobe.xmp", None)
        copies.append(copy)
    options: dict[str, Any] = {"save_all": True, "append_images": copies[1:]}
    if kind != "TIFF":
        options.update(duration=durations, loop=copies[0].info.get("loop", 0))
    return copies[0], options


def contact_sheet(images: list[Path], target: Path, *, tile: int = 200, columns: int = 4, limit: int = 12) -> bool:
    """A picture of the first images side by side, for the page of the record to show at a glance what it holds.

    Args:
        images: The images, in order.
        target: The JPEG to write.
        tile: Side of each square, in pixels.
        columns: Squares per row.
        limit: Most images shown.

    Returns:
        Whether it was made; False if no image could be read.
    """
    shown: list[Image.Image] = []
    for path in images:
        if len(shown) == limit:
            break
        try:
            with Image.open(path) as image:
                image.draft("RGB", (tile * 2, tile * 2))
                ImageOps.exif_transpose(image, in_place=True)
                thumb = image.convert("RGB")
                thumb.thumbnail((tile, tile))
                shown.append(thumb)
        except Exception:  # noqa: BLE001 — what Pillow cannot read is left out of the sheet, and is in the quality report
            continue
    if not shown:
        return False
    rows = -(-len(shown) // columns)
    sheet = Image.new("RGB", (columns * tile, rows * tile), (245, 245, 245))
    for index, thumb in enumerate(shown):
        sheet.paste(thumb, ((index % columns) * tile + (tile - thumb.width) // 2, (index // columns) * tile + (tile - thumb.height) // 2))
    sheet.save(target, "JPEG", quality=80)
    return True


def inspect_image(path: Path) -> dict[str, Any]:
    """What an image says of itself, read from the file and never from anywhere else.

    Args:
        path: The image.

    Returns:
        ``file_format``, ``file_size_bytes``, ``width``, ``height``, ``has_gps`` and ``checksum_sha256``; ``error`` if it cannot be read
        as an image (the size and the checksum are still there).
    """
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    found: dict[str, Any] = {
        "file_format": None, "mime_type": None, "file_size_bytes": path.stat().st_size, "width": None, "height": None, "has_gps": False,
        "checksum_sha256": digest.hexdigest(),
    }
    try:
        with Image.open(path) as image:
            found.update(file_format=image.format, mime_type=Image.MIME.get(image.format or ""), width=image.width, height=image.height, has_gps=_positioned(image))
    except Exception as exc:  # noqa: BLE001 — a file that cannot be read is a line of the report
        found["error"] = f"{type(exc).__name__}: {exc}"
    return found


def _iso(value: str) -> bool:
    """Whether a text is an ISO 8601 date or date and time.

    Args:
        value: The text.

    Returns:
        Whether it is.

    Examples:
        >>> _iso("2026-10-14T20:15:32Z"), _iso("2026-10-14"), _iso("14/10/2026")
        (True, True, False)
    """
    try:
        datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return False
    return True


COORDINATE_COLUMNS = ("latitude", "longitude")


def published_catalog(path: Path, privacy: Optional[Privacy]) -> str:
    """The ``catalog.csv`` as it is published: with its coordinates as ``privacy.coordinates`` says they are.

    ``generalized`` rounds them to ``coordinate_decimals`` places and ``omitted`` removes their columns; any other value, or no
    privacy section, leaves the file as the authors wrote it. The original is not changed.

    Args:
        path: The ``catalog.csv`` of the authors.
        privacy: The privacy section of ``gallery.yaml``, if it has one.

    Returns:
        The text of the CSV to publish.

    Raises:
        InvalidProduct: it is not valid (see ``read_catalog``).
    """
    text = path.read_text(encoding="utf-8-sig")
    mode = privacy.coordinates if privacy else None
    if mode not in ("generalized", "omitted"):
        return text
    read_catalog(path)  # the file has to be valid before anything of it is rewritten
    reader = csv.DictReader(io.StringIO(text))
    columns = [c for c in (reader.fieldnames or []) if not (mode == "omitted" and c in COORDINATE_COLUMNS)]
    decimals = privacy.coordinate_decimals if privacy else 2
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=columns, lineterminator="\n", extrasaction="ignore")
    writer.writeheader()
    for row in reader:
        if mode == "generalized":
            for column in COORDINATE_COLUMNS:
                if (row.get(column) or "").strip():
                    row[column] = f"{float(row[column]):.{decimals}f}"
        writer.writerow(row)
    return out.getvalue()


def read_catalog(path: Path) -> list[dict[str, str]]:
    """Reads the ``catalog.csv`` of the authors.

    Args:
        path: The file.

    Returns:
        One dict per row, with only the columns that are in the file and the values that are not blank.

    Raises:
        InvalidProduct: it has no ``filename`` column, a column that is not one of ``USER_COLUMNS``, a file named twice, or a value
            that is not what its column takes (a date, a latitude…).
    """
    try:
        text = path.read_text(encoding="utf-8-sig")
    except (OSError, UnicodeDecodeError) as exc:
        raise InvalidProduct(f"{path} cannot be read as UTF-8 text: {exc}") from exc
    reader = csv.DictReader(io.StringIO(text))
    columns = reader.fieldnames or []
    if "filename" not in columns:
        raise InvalidProduct(f"{path} needs a `filename` column, which says what image each row is about.")
    unknown = [c for c in columns if c not in USER_COLUMNS]
    if unknown:
        raise InvalidProduct(f"{path} has columns that are not known: {', '.join(unknown)}. Known: {', '.join(USER_COLUMNS)}.")
    rows, problems, seen = [], [], set()
    for number, raw in enumerate(reader, start=2):
        if any((value or "").strip() for value in raw.get(None) or []):
            problems.append(f"row {number} has more fields than the header: put quotes around a value with a comma")
        row = {key: (value or "").strip() for key, value in raw.items() if key and (value or "").strip()}
        if not row.get("filename"):
            if row:
                problems.append(f"row {number} has no filename")
            continue
        if row["filename"] in seen:
            problems.append(f"row {number}: {row['filename']} is twice")
        seen.add(row["filename"])
        if row.get("captured_at") and not _iso(row["captured_at"]):
            problems.append(f"row {number}: captured_at {row['captured_at']!r} is not ISO 8601")
        for key, low, high in (("latitude", -90, 90), ("longitude", -180, 180)):
            if row.get(key):
                try:
                    if not low <= float(row[key]) <= high:
                        raise ValueError
                except ValueError:
                    problems.append(f"row {number}: {key} {row[key]!r} is not a number between {low} and {high}")
        rows.append(row)
    if problems:
        shown = "; ".join(problems[:MAX_EXAMPLES]) + (f"; and {len(problems) - MAX_EXAMPLES} more" if len(problems) > MAX_EXAMPLES else "")
        raise InvalidProduct(f"{path} is not valid: {shown}.")
    return rows


def catalog_input_csv(rows: list[dict[str, str]]) -> str:
    """The text of a ``catalog.csv`` for the rows an editor gives.

    Only the columns some row has a value for are written, in the order of ``USER_COLUMNS``, and a row that says nothing besides
    its ``filename`` is left out: the image is described by what it says of itself.

    Args:
        rows: One dict per image, with ``filename`` and the columns it has.

    Returns:
        The CSV; empty if no row says anything.

    Examples:
        >>> print(catalog_input_csv([{"filename": "a.jpg", "title": "A", "tags": " "}, {"filename": "b.jpg"}]), end="")
        filename,title
        a.jpg,A
        >>> catalog_input_csv([{"filename": "b.jpg"}])
        ''
    """
    clean = [
        {k: v.strip() for k, v in row.items() if k in USER_COLUMNS and isinstance(v, str) and v.strip()}
        for row in rows
    ]
    clean = [row for row in clean if row.get("filename") and len(row) > 1]
    if not clean:
        return ""
    columns = ["filename", *(c for c in USER_COLUMNS if c != "filename" and any(c in row for row in clean))]
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=columns, lineterminator="\n")
    writer.writeheader()
    writer.writerows(clean)
    return out.getvalue()


def match_rows(rows: list[dict[str, str]], relative_paths: list[str]) -> tuple[dict[str, dict[str, str]], list[str]]:
    """Matches each row of the catalog to its image.

    A row names an image by its path under ``images/`` or, if only one image has that name, by the name alone: a folder spread over
    subfolders for the Hub keeps the names.

    Args:
        rows: What ``read_catalog`` gave.
        relative_paths: The paths of the images under ``images/``.

    Returns:
        The row of each path that has one, and the names of the rows that match no image.

    Examples:
        >>> match_rows([{"filename": "a.jpg", "title": "A"}, {"filename": "zz.jpg"}], ["x/a.jpg", "b.jpg"])
        ({'x/a.jpg': {'filename': 'a.jpg', 'title': 'A'}}, ['zz.jpg'])
    """
    by_name = Counter(Path(p).name for p in relative_paths)
    found: dict[str, dict[str, str]] = {}
    lost = []
    for row in rows:
        name = row["filename"].replace("\\", "/").removeprefix("images/")
        if name in relative_paths:
            found[name] = row
            continue
        candidates = [p for p in relative_paths if Path(p).name == Path(name).name]
        if by_name[Path(name).name] == 1 and len(candidates) == 1 and "/" not in name:
            found[candidates[0]] = row
        else:
            lost.append(row["filename"])
    return found, lost


def build_catalog(images: list[tuple[str, Path]], rows: list[dict[str, str]]) -> tuple[list[dict[str, Any]], list[str], list[str]]:
    """The catalog of the record: what each image says of itself and what the authors said of it.

    Args:
        images: Each image's path under ``images/`` and its file.
        rows: What ``read_catalog`` gave; none if the authors wrote no catalog.

    Returns:
        One entry per image, in order of path; the columns of the authors that are in use, in the order of ``USER_COLUMNS``; and the
        names of the rows of the catalog that match no image.
    """
    matched, lost = match_rows(rows, [relative for relative, _ in images])
    used = [c for c in USER_COLUMNS if c not in ("filename", "image_id") and any(c in row for row in rows)]
    entries = []
    for index, (relative, path) in enumerate(images, start=1):
        row = matched.get(relative, {})
        entry: dict[str, Any] = {"image_id": row.get("image_id") or f"image_{index:06d}", "filename": f"images/{relative}"}
        entry.update(inspect_image(path))
        for column in used:
            entry[column] = row.get(column, "")
        entry["_in_catalog"] = bool(row)
        entries.append(entry)
    return entries, used, lost


def catalog_csv(entries: list[dict[str, Any]], used: list[str]) -> str:
    """The ``image_catalog.csv``.

    Args:
        entries: What ``build_catalog`` gave.
        used: The columns of the authors in use.

    Returns:
        The CSV: identification and file first, then the columns of the authors, then the hash.
    """
    head = ["image_id", "filename", "file_format", "mime_type", "file_size_bytes", "width", "height", "has_gps", *used, "checksum_sha256"]
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(head)
    for entry in entries:
        writer.writerow([("true" if entry[c] else "false") if c == "has_gps" else ("" if entry.get(c) is None else entry.get(c, "")) for c in head])
    return out.getvalue()


def _table(rows: list[tuple[str, str]], head: tuple[str, str]) -> str:
    """A table of two columns.

    Args:
        rows: Its rows.
        head: Its titles.

    Returns:
        The table.

    Examples:
        >>> _table([("JPEG", "3")], ("Format", "Images"))
        '| Format | Images |\\n|--------|--------|\\n| JPEG | 3 |\\n'
    """
    return "".join([f"| {head[0]} | {head[1]} |\n", "|--------|--------|\n", *[f"| {a} | {b} |\n" for a, b in rows]])


def _section(title: str, body: str) -> str:
    """A section of a document; nothing if it has no body.

    Args:
        title: Its heading.
        body: Its text.

    Returns:
        The section, ending in a blank line.
    """
    return f"## {title}\n\n{body.strip()}\n\n" if body and body.strip() else ""


def _line(label: str, value: Any) -> str:
    """A line of a list, or nothing if there is no value.

    Args:
        label: What it is.
        value: Its value.

    Returns:
        The line, with its break.

    Examples:
        >>> _line("Method", "Camera trapping"), _line("Method", None)
        ('- **Method:** Camera trapping\\n', '')
    """
    return f"- **{label}:** {value}\n" if value else ""


def has_methodology(card: Any) -> bool:
    """Whether the card says how the images were obtained, chosen or treated, or what was done about privacy.

    Args:
        card: The ``GalleryCard``.

    Returns:
        Whether any of those sections has something in it.
    """
    acquisition = card.acquisition.model_dump() if card.acquisition else {}
    privacy = card.privacy.model_dump(exclude_defaults=True) if card.privacy else {}
    return any(v for v in (*acquisition.values(), *privacy.values(), card.selection, card.processing, card.ethics))


def filenames(card: Any) -> list[str]:
    """The documents of a gallery, in the order of the README.

    Args:
        card: The ``GalleryCard``.

    Returns:
        The catalog, the metadata, the dictionary and the quality report always; the methodology when there is something for it;
        and a contact sheet of the images, for the page of the record to preview.
    """
    names = [IMAGE_CATALOG_FILENAME, GALLERY_METADATA_FILENAME, DATA_DICTIONARY_FILENAME, QUALITY_REPORT_FILENAME]
    if has_methodology(card):
        names.append(METHODOLOGY_FILENAME)
    names.append(CONTACT_SHEET_FILENAME)
    return names


def render_methodology(card: Any) -> Optional[str]:
    """How the images were obtained, chosen and treated, and what was done about privacy.

    Args:
        card: The ``GalleryCard``.

    Returns:
        The Markdown; None if there is nothing to say.
    """
    if not has_methodology(card):
        return None
    out = f"# Methodology: {card.title or 'the gallery'}\n\n"
    a = card.acquisition
    if a:
        period = " to ".join(p for p in (a.period_start, a.period_end) if p)
        out += _section("Acquisition", "".join([
            _line("Method", a.method), _line("Devices", ", ".join(a.devices)), _line("Protocol", a.protocol),
            _line("Period", period), _line("Area", a.area),
        ]))
    out += _section("Selection of the images", card.selection or "")
    out += _section("Processing", card.processing or "")
    p = card.privacy
    if p:
        out += _section("Privacy", _line("Coordinates", p.coordinates) + _line("GPS removed from the images", "yes" if p.strip_gps else None)
                        + (f"\n{p.notes}\n" if p.notes else ""))
    out += _section("Ethical considerations", card.ethics or "")
    return out.rstrip() + "\n"


def render_data_dictionary(used: list[str], filled: dict[str, int], total: int) -> str:
    """Explains each column of ``image_catalog.csv``.

    Args:
        used: The columns of the authors in use.
        filled: How many images have a value in each of them.
        total: How many images there are.

    Returns:
        The Markdown.
    """
    out = "# Data dictionary: image_catalog.csv\n\nOne row per image. The columns computed from the files are always there; those the authors "
    out += "wrote are there only if the gallery has them.\n\n"
    rows = [("image_id", "Stable identifier of the image."), ("filename", "Path of the file in the publication.")]
    rows += [(c, COMPUTED_COLUMNS[c]) for c in ("file_format", "mime_type", "file_size_bytes", "width", "height", "has_gps")]
    rows += [(c, f"{USER_COLUMNS[c]} Filled in {filled.get(c, 0)} of {total} images.") for c in used]
    rows.append(("checksum_sha256", COMPUTED_COLUMNS["checksum_sha256"]))
    return out + _table(rows, ("Column", "Description"))


# The checks the source step of a gallery offers: what is wrong between the images, the catalog and the card, one by one.
# {id: (label, what it looks over, how failures are counted, how strict it is by default)}
SOURCE_CHECKS: dict[str, tuple[str, str, tuple[str, str], str]] = {
    "catalog_rows": (
        "Every row of the catalog matches an image", "A row of catalog.csv whose file is not in the gallery describes nothing",
        ("row", "rows"), "warn",
    ),
    "catalog_coverage": (
        "Every image has a row in the catalog", "With a catalog, an image without a row is published with nothing said of it",
        ("image", "images"), "warn",
    ),
    "image_ids": (
        "Every image has its own image_id", "Two images with the same identifier cannot be told apart in the catalog",
        ("identifier", "identifiers"), "warn",
    ),
    "repeated_files": (
        "No image is there twice", "Files with the same content weigh in the record twice and count twice",
        ("group", "groups"), "warn",
    ),
    "readable_images": (
        "Every file can be read as an image", "A file that is not an image is published as it is, with nothing computed from it",
        ("file", "files"), "warn",
    ),
    "acquisition_period": (
        "Every image was taken within the period of acquisition", "The description and the catalog contradict each other",
        ("image", "images"), "warn",
    ),
    "gps_privacy": (
        "No image carries the GPS that the privacy says is not published", "With coordinates omitted or generalized, the exact position stays in the EXIF data of the image",
        ("image", "images"), "must",
    ),
    "image_licenses": (
        "Every image has the license of the gallery", "The record carries only the license of the gallery, not the one of an image",
        ("image", "images"), "warn",
    ),
}


def coherence_failures(card: Any, entries: list[dict[str, Any]], used: list[str], lost: list[str]) -> dict[str, list[str]]:
    """What does not agree between the images, the catalog and the card, check by check.

    Args:
        card: The ``GalleryCard``.
        entries: What ``build_catalog`` gave.
        used: The columns of the authors in use.
        lost: The rows of the catalog that match no image.

    Returns:
        For each check of ``SOURCE_CHECKS``, the things that fail it; empty if it passes. A check that does not apply is empty.

    Examples:
        >>> from types import SimpleNamespace as N
        >>> card = N(license="CC0-1.0", privacy=None, acquisition=None)
        >>> e = {"filename": "images/a.jpg", "image_id": "i1", "checksum_sha256": "x", "has_gps": False, "_in_catalog": True}
        >>> coherence_failures(card, [e], [], ["gone.jpg"])["catalog_rows"]
        ['gone.jpg']
    """
    failures: dict[str, list[str]] = {check: [] for check in SOURCE_CHECKS}
    failures["catalog_rows"] = list(lost)
    if any(e["_in_catalog"] for e in entries):
        failures["catalog_coverage"] = [e["filename"] for e in entries if not e["_in_catalog"]]
    ids: dict[str, list[str]] = {}
    for e in entries:
        ids.setdefault(e["image_id"], []).append(e["filename"])
    failures["image_ids"] = [f"{i} ({', '.join(f)})" for i, f in ids.items() if len(f) > 1]
    by_hash: dict[str, list[str]] = {}
    for e in entries:
        by_hash.setdefault(e["checksum_sha256"], []).append(e["filename"])
    failures["repeated_files"] = [", ".join(f[:3]) for f in by_hash.values() if len(f) > 1]
    failures["readable_images"] = [e["filename"] for e in entries if e.get("error")]
    period = card.acquisition
    if period and period.period_start and period.period_end:
        start, end = period.period_start[:10], period.period_end[:10]
        failures["acquisition_period"] = [e["filename"] for e in entries if e.get("captured_at") and not start <= e["captured_at"][:10] <= end]
    policy = card.privacy.coordinates if card.privacy else None
    if policy in ("omitted", "generalized") and not card.privacy.strip_gps:
        # One that cannot be read may say where it was taken too.
        failures["gps_privacy"] = [e["filename"] for e in entries if e["has_gps"] or e.get("error")]
    if "license" in used:
        failures["image_licenses"] = [e["filename"] for e in entries if e.get("license") and e["license"] != card.license]
    return failures


def coherence_problems(card: Any, entries: list[dict[str, Any]], used: list[str], lost: list[str]) -> list[str]:
    """What does not agree between the images, the catalog and the card.

    They are warnings: the gallery can be published, but the author is told. Only what is wrong in itself stops it, and that is
    checked when the files are read (a column that is not known, a file named twice, a value that is not a date).

    Args:
        card: The ``GalleryCard``.
        entries: What ``build_catalog`` gave.
        used: The columns of the authors in use.
        lost: The rows of the catalog that match no image.

    Returns:
        One sentence for each problem; none if all agrees.

    Examples:
        >>> from types import SimpleNamespace as N
        >>> card = N(license="CC0-1.0", privacy=None, acquisition=N(period_start="2024-03-01", period_end="2024-09-30"))
        >>> e = {"filename": "images/a.jpg", "image_id": "i1", "checksum_sha256": "x", "has_gps": False, "_in_catalog": True,
        ...      "captured_at": "2025-01-02T10:00:00Z", "license": "CC-BY-4.0", "width": 4}
        >>> coherence_problems(card, [e], ["captured_at", "license"], ["gone.jpg"])  # doctest: +NORMALIZE_WHITESPACE
        ['1 row(s) of catalog.csv match no image: gone.jpg.',
         '1 image(s) were taken outside the period of acquisition (2024-03-01 to 2024-09-30): images/a.jpg.',
         "1 image(s) have a license other than the gallery's (CC0-1.0): the record carries only the one of the gallery."]
    """
    failures = coherence_failures(card, entries, used, lost)

    def names(items: list[str]) -> str:
        return ", ".join(items[:MAX_EXAMPLES]) + (" …" if len(items) > MAX_EXAMPLES else "")

    problems: list[str] = []
    if found := failures["catalog_rows"]:
        problems.append(f"{len(found)} row(s) of catalog.csv match no image: {names(found)}.")
    if found := failures["catalog_coverage"]:
        problems.append(f"{len(found)} image(s) have no row in catalog.csv: {names(found)}.")
    if found := failures["image_ids"]:
        problems.append(f"{len(found)} image_id(s) are given to more than one image: {names(found)}.")
    if found := failures["repeated_files"]:
        problems.append(f"{len(found)} group(s) of images have the same content: {names(found)}.")
    if found := failures["readable_images"]:
        problems.append(f"{len(found)} file(s) cannot be read as images: {names(found)}.")
    if found := failures["acquisition_period"]:
        start, end = card.acquisition.period_start[:10], card.acquisition.period_end[:10]
        problems.append(f"{len(found)} image(s) were taken outside the period of acquisition ({start} to {end}): {names(found)}.")
    if found := failures["gps_privacy"]:
        problems.append(
            f"The catalog says coordinates are {card.privacy.coordinates}, but {len(found)} image(s) still carry their exact GPS position in "
            f"the EXIF data: set privacy.strip_gps to remove it ({names(found)})."
        )
    if found := failures["image_licenses"]:
        problems.append(
            f"{len(found)} image(s) have a license other than the gallery's ({card.license or 'none'}): the record carries only the one of the gallery."
        )
    return problems


def render_quality_report(card: Any, entries: list[dict[str, Any]], used: list[str], lost: list[str]) -> str:
    """What was found in the images: counts, formats, resolutions, duplicates, files that cannot be read and positions.

    Args:
        card: The ``GalleryCard``.
        entries: What ``build_catalog`` gave.
        used: The columns of the authors in use.
        lost: The rows of the catalog that match no image.

    Returns:
        The Markdown.
    """
    out = f"# Quality report: {card.title or 'the gallery'}\n\n"
    total = len(entries)
    sizes = [e["file_size_bytes"] for e in entries]
    out += _section("Images", _line("Images", total) + _line("Total size", f"{sum(sizes)} bytes"))
    problems = coherence_problems(card, entries, used, lost)
    out += _section("Checks", "".join(f"- {p}\n" for p in problems) if problems else "The images, the catalog and gallery.yaml agree.")
    formats = Counter(e["file_format"] or "unreadable" for e in entries)
    out += _section("Formats", _table([(k, str(v)) for k, v in sorted(formats.items())], ("Format", "Images")))
    readable = [e for e in entries if e["width"]]
    if readable:
        smallest = min(readable, key=lambda e: e["width"] * e["height"])
        largest = max(readable, key=lambda e: e["width"] * e["height"])
        out += _section("Resolution", _line("Smallest", f"{smallest['width']} x {smallest['height']}")
                        + _line("Largest", f"{largest['width']} x {largest['height']}")
                        + _line("Different sizes", len({(e["width"], e["height"]) for e in readable})))
    by_hash: dict[str, list[str]] = {}
    for e in entries:
        by_hash.setdefault(e["checksum_sha256"], []).append(e["filename"])
    duplicates = [names for names in by_hash.values() if len(names) > 1]
    out += _section("Duplicates", (f"{len(duplicates)} group(s) of identical files:\n\n" + "".join(
        f"- {', '.join(names[:5])}{' …' if len(names) > 5 else ''}\n" for names in duplicates[:MAX_EXAMPLES]
    )) if duplicates else "No two images have the same content.")
    broken = [e for e in entries if e.get("error")]
    out += _section("Files that cannot be read as images", "".join(f"- {e['filename']}: {e['error']}\n" for e in broken[:MAX_EXAMPLES]) if broken else "None.")
    located = sum(1 for e in entries if e["has_gps"])
    privacy = card.privacy.coordinates if card.privacy and card.privacy.coordinates else None
    positions = _line("Images with a GPS position in their EXIF data", f"{located} of {total}")
    if "latitude" not in used and "longitude" not in used and privacy == "omitted":
        positions += _line("Coordinates", "omitted: the catalog has no coordinates")
    if "latitude" in used or "longitude" in used:
        positions += _line("Images with coordinates in the catalog", sum(1 for e in entries if e.get("latitude")))
        positions += _line("Coordinates", privacy or "not said: set privacy.coordinates in gallery.yaml (exact, generalized or omitted)")
        if privacy == "generalized":
            positions += _line("Decimals kept", card.privacy.coordinate_decimals)
    out += _section("Positions", positions)
    if used:
        total_rows = sum(1 for e in entries if e["_in_catalog"])
        rights = [(label, sum(1 for e in entries if e.get(col))) for label, col in (
            ("creator", "creator"), ("source", "source"), ("license", "license"), ("copyright holder", "copyright_holder"),
            ("alternative text", "alt_text"),
        ) if col in used]
        rights_body = "".join(f"- **With {label}:** {n} of {total}\n" for label, n in rights)
        if rights_body:
            rights_body += ("\nThe images without a license take the one of the gallery"
                            f"{' (' + card.license + ')' if card.license else ''}.\n")
        out += _section("Rights and provenance", rights_body)
        with_row = total_rows
        body = _line("Images with a row in catalog.csv", f"{with_row} of {total}")
        if lost:
            body += f"- Rows that match no image: {', '.join(lost[:MAX_EXAMPLES])}{' …' if len(lost) > MAX_EXAMPLES else ''}\n"
        years = Counter(e["captured_at"][:4] for e in entries if e.get("captured_at"))
        if years:
            body += "\n" + _table([(y, str(n)) for y, n in sorted(years.items())], ("Year", "Images"))
        species = Counter(e["species"] for e in entries if e.get("species"))
        if species:
            body += "\n" + _table([(s, str(n)) for s, n in species.most_common()], ("Species", "Images"))
        out += _section("Catalog", body)
    return out.rstrip() + "\n"


def build_gallery_metadata(card: Any, authors: list[dict], entries: list[dict[str, Any]], used: list[str]) -> str:
    """The machine-readable summary of the gallery.

    Args:
        card: The ``GalleryCard``.
        authors: Who made it.
        entries: What ``build_catalog`` gave.
        used: The columns of the authors in use.

    Returns:
        JSON, with only what the card says and what was computed from the images.
    """
    readable = [e for e in entries if e["width"]]
    dates = sorted(e["captured_at"] for e in entries if e.get("captured_at"))
    a = card.acquisition
    collection: dict[str, Any] = {
        "total_images": len(entries), "image_formats": sorted({e["file_format"] for e in entries if e["file_format"]}),
        "total_size_bytes": sum(e["file_size_bytes"] for e in entries), "images_with_gps": sum(1 for e in entries if e["has_gps"]),
    }
    if readable:
        collection["resolution"] = {
            "min": [min(readable, key=lambda e: e["width"] * e["height"])[k] for k in ("width", "height")],
            "max": [max(readable, key=lambda e: e["width"] * e["height"])[k] for k in ("width", "height")],
        }
    start = (a.period_start if a else None) or (dates[0][:10] if dates else None)
    end = (a.period_end if a else None) or (dates[-1][:10] if dates else None)
    if start or end:
        collection["temporal_coverage"] = {"start": start, "end": end}
    species = sorted({str(e.get("scientific_name") or e.get("species")) for e in entries if e.get("scientific_name") or e.get("species")})
    if species:
        collection["species"] = species
    withheld = sum(1 for e in entries if e.get("license") and e["license"] != card.license)
    rights = {"default_license": card.license, "license_scope": "images", "images_with_their_own_license": withheld}
    accessibility = {
        "alt_text_available": any(e.get("alt_text") for e in entries), "captions_available": any(e.get("caption") for e in entries),
        "images_with_alt_text": sum(1 for e in entries if e.get("alt_text")),
    }
    provenance = {
        "images_with_creator": sum(1 for e in entries if e.get("creator")), "images_with_source": sum(1 for e in entries if e.get("source")),
        "processing_applied": bool(card.processing), "gps_removed": bool(card.privacy and card.privacy.strip_gps),
    } if "creator" in used or "source" in used or card.processing else None
    gallery = {
        "title": card.title, "description": card.description, "version": card.version, "language": card.language,
        "license": card.license, "metadata_license": card.metadata_license, "credit": card.credit, "keywords": card.keywords,
        "created": datetime.now().date().isoformat(),
    }
    data: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION, "gallery": gallery, "collection": collection, "rights": rights,
        "accessibility": accessibility, "provenance": provenance,
        "acquisition": a.model_dump(exclude_none=True) if a else None, "selection": card.selection, "processing": card.processing,
        "privacy": card.privacy.model_dump(exclude_none=True, exclude_defaults=True) if card.privacy else None, "ethics": card.ethics,
        "authors": authors, "grants": [g.model_dump(exclude_none=True) for g in card.grants],
        "files": {"catalog": IMAGE_CATALOG_FILENAME, "images_directory": "images/", "catalog_columns": ["image_id", "filename", *used]},
    }
    clean = {k: ({kk: vv for kk, vv in v.items() if vv not in (None, "", [], {})} if isinstance(v, dict) else v) for k, v in data.items()}
    return json.dumps({k: v for k, v in clean.items() if v not in (None, "", [], {})}, indent=2, ensure_ascii=False) + "\n"
