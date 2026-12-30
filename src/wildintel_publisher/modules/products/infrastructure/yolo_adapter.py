"""ProductAdapter for YOLO-format datasets — proves the ProductAdapter
abstraction actually generalizes beyond Camtrap DP.

Expected layout:
    images/
    ├── train/
    │   ├── img001.jpg
    │   └── ...
    ├── val/
    │   └── ...
    └── test/          (optional — train/val are required, test isn't)
        └── ...
    labels/              (optional — YOLO training labels, one .txt per image,
    ├── train/            same train/val/test split layout as images/;
    │   └── ...            validated if present, see _validate_labels)
    ├── val/
    └── test/
        └── ...
    data.yaml
    <anything else>      (optional — extra files/folders such as a statistics/
                          or lists/ folder, a paper, a .docx README...; gathered under additional_info/, see copy_extra_files)

Validation (see YoloAdapter.validate) is done with Pydantic models:
YoloDataYaml for data.yaml itself (split paths, nc vs names) and
YoloLabelLine for every line of every labels/ file (class id within nc,
normalized coordinates in [0, 1], bounding-box or polygon shape).
Structural problems raise; images with no label file (background images,
legitimate in YOLO) and label files with no image are only warnings (see
check_dataset, which returns them).

The web wizard never edits the user's own dataset: it works on a working
copy holding just data.yaml plus a pointer back to the original directory
for images/ and labels/ (see create_working_copy/dataset_root).

data.yaml is the standard YOLO config (train/val/test split paths, nc,
names) plus a handful of optional top-level keys this tool reads for
metadata.json (not part of the YOLO spec itself, but harmless extra keys
that YOLO training scripts simply ignore): title, description, version,
license (a string treated as the license id, or a {id, name, url} mapping),
authors (a list of {name, affiliation}), homepage, funding (extra text
appended to the README's Funding section), acknowledgements (same, for
the Acknowledgements section), publisher (a {name,
website, email} mapping) and copyright_holders (a list of names).

Unlike Camtrap DP, a YOLO dataset's images are already local, plain files —
there's no per-image "public/private" flag, no remote URL to mirror or link
to. So `mirror` is accepted (for interface parity with the Camtrap DP
adapter) but has no effect: the images/ tree is always copied in full,
regardless of the "Mode" (Mirror/Link) the user picked in the wizard.
"""
from __future__ import annotations

import html
import json
import logging
import os
import re
import shutil
import struct
import zipfile
from pathlib import Path, PurePosixPath
from typing import Callable, Annotated, Any, NamedTuple, Optional

import yaml
from PIL import Image
from pydantic import (
    BaseModel, BeforeValidator, ConfigDict, Field, NonNegativeInt, TypeAdapter, ValidationError,
    ValidationInfo, field_validator, model_validator,
)
from pydantic_core import ErrorDetails

from wildintel_publisher.modules.products.infrastructure.card_yaml import refuse_credentials, load_card_yaml
from wildintel_publisher.shared.archives import member_path
from wildintel_publisher.shared.keywords import normalize_keywords
from wildintel_publisher.shared.orcid import normalize_orcid
from wildintel_publisher.shared.ror import normalize_ror
from wildintel_publisher.modules.products.domain.ports import ProductAdapter
from wildintel_publisher.modules.products.domain.tables import image_bucket
from wildintel_publisher.modules.products.infrastructure import common, product
from wildintel_publisher.modules.products.infrastructure import yolo_documentation as documentation
from wildintel_publisher.modules.products.infrastructure.image_gallery_documentation import strip_gps
from wildintel_publisher.shared.errors import InvalidProduct, InvalidRequest

DATA_YAML_FILENAME = "data.yaml"
IMAGES_DIRNAME = "images"
LABELS_DIRNAME = "labels"
REQUIRED_SPLITS = ["train", "val"]
OPTIONAL_SPLITS = ["test"]
# Same set Ultralytics itself accepts (ultralytics.data.utils.IMG_FORMATS).
# How many classes the description of a record lists; the rest is counted.
SUMMARY_MAX_CLASSES = 50
IMAGE_SUFFIXES = {".bmp", ".dng", ".jpeg", ".jpg", ".mpo", ".png", ".tif", ".tiff", ".webp", ".pfm", ".heic"}
# How many individual problems each validation error message lists before
# summarizing the rest as a count — a broken export can have thousands.
MAX_REPORTED_PROBLEMS = 10

# Written into a web-wizard session's working copy (see
# create_working_copy) — points at the user's own dataset directory, where
# images/ and labels/ keep being read from, so only data.yaml needs copying.
SOURCE_POINTER_FILENAME = product.SOURCE_POINTER_FILENAME
REMOVE_GPS_KEY = "remove_gps"  # of data.yaml
_AUTHOR_IDS = {"orcid": normalize_orcid, "ror": normalize_ror}

# Top-level names that are never "extra files": handled on their own
# (data.yaml, images/, labels/), pipeline bookkeeping (the source pointer), or
# editor leftovers nobody wants published (LibreOffice's .~lock.<file>#, .git).
_NOT_EXTRA_NAMES = {DATA_YAML_FILENAME, IMAGES_DIRNAME, LABELS_DIRNAME, SOURCE_POINTER_FILENAME, product.HUB_VIEWER_FILENAME, ".git"}
HF_METADATA_JSONL = "metadata.jsonl"
# Tags of the Hugging Face card of every AI Dataset; its own keywords come after them.
_BASE_TAGS = ["wildlife", "camera-trap", "yolo"]
ADDITIONAL_INFO_DIRNAME = "additional_info"

logger = logging.getLogger(__name__)


def _data_yaml_path(directory: Path) -> Path:
    """Where data.yaml goes.

    Args:
        directory: The folder of the dataset.

    Returns:
        The file.
    """
    return directory / DATA_YAML_FILENAME


def _link_or_copy(source: str, target: str) -> str:
    """Hard links a file, or copies it where it can't.

    The images take no space; nothing here rewrites one in place, so the user's dataset stays as it was. A target that is
    there already may be a link to a file of another dataset: its name is removed, never written over.

    Args:
        source: The file.
        target: The new name.

    Returns:
        The target.
    """
    if os.path.exists(target):
        if os.path.samefile(source, target):
            return target
        os.unlink(target)
    try:
        os.link(os.path.realpath(source), target)  # never a link to a link, which would be left behind
    except OSError:
        shutil.copy2(source, target)
    return target


def _is_private(name: str) -> bool:
    """Whether a file or folder is never published: a hidden one, or what macOS adds to a zip.

    Args:
        name: Its name.

    Returns:
        True when so.

    Examples:
        >>> _is_private(".env"), _is_private("__MACOSX"), _is_private("notes.txt")
        (True, True, False)
    """
    return name.startswith(".") or name == "__MACOSX"


def _private_among(directory: str, names: list[str]) -> list[str]:
    """What ``shutil.copytree`` leaves out.

    Args:
        directory: The folder being copied.
        names: What is in it.

    Returns:
        The private ones.
    """
    return [name for name in names if _is_private(name)]


def _copy_splits(source_dir: Path, target_dir: Path, dirname: str) -> None:
    """Links or copies the splits there are of a folder, ``images`` or ``labels``.

    Args:
        source_dir: The dataset.
        target_dir: Where to.
        dirname: ``images`` or ``labels``.
    """
    source_root = source_dir / dirname
    target_root = target_dir / dirname
    for split in [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]:
        split_dir = source_root / split
        if split_dir.is_dir():
            shutil.copytree(split_dir, target_root / split, dirs_exist_ok=True, copy_function=_link_or_copy, ignore=_private_among)


def _is_extra_entry(entry: Path) -> bool:
    """Whether a top-level entry is something the authors sent along.

    Args:
        entry: The entry.

    Returns:
        False for data.yaml, images, labels, the pointer and what is private (see ``_is_private``).

    Examples:
        >>> _is_extra_entry(Path("statistics")), _is_extra_entry(Path("data.yaml")), _is_extra_entry(Path(".~lock.a.csv#"))
        (True, False, False)
    """
    return entry.name not in _NOT_EXTRA_NAMES and not _is_private(entry.name)


def _extra_entries(root: Path, *, own_metadata_json: bool) -> list[Path]:
    """The files and folders of the root besides data.yaml, images and labels.

    Args:
        root: The root of the dataset.
        own_metadata_json: Whether a metadata.json at the root is this app's own: it is when the root is the input folder.

    Returns:
        Them, sorted.
    """
    return sorted(
        entry for entry in root.iterdir()
        if _is_extra_entry(entry) and not (own_metadata_json and entry.name == product.METADATA_FILENAME)
    )


def _loose_extras(root: Path, *, own_metadata_json: bool) -> list[Path]:
    """The extras loose in the root: all but the folder ``additional_info`` itself.

    Args:
        root: The root of the dataset.
        own_metadata_json: Whether a metadata.json at the root is this app's own: it is when the root is the input folder.

    Returns:
        Them.
    """
    return [e for e in _extra_entries(root, own_metadata_json=own_metadata_json) if e.name != ADDITIONAL_INFO_DIRNAME]


def has_content(directory: Path) -> bool:
    """Whether a folder is there and has something.

    Args:
        directory: The folder.

    Returns:
        True when so.
    """
    return directory.is_dir() and any(not _is_private(p.name) for p in directory.iterdir())


def copy_extra_files(root: Path, output_dir: Path, *, own_metadata_json: bool) -> None:
    """Gathers what is extra in the root under ``additional_info/``, so it never collides with a generated file.

    The dataset's own ``additional_info/`` is copied as it is when there is nothing loose; otherwise it moves one level down.

    Args:
        root: The root of the dataset.
        output_dir: The folder of the export.
        own_metadata_json: Whether a metadata.json at the root is this app's own: it is when the root is the input folder.
    """
    existing = root / ADDITIONAL_INFO_DIRNAME
    loose = _loose_extras(root, own_metadata_json=own_metadata_json)
    target = output_dir / ADDITIONAL_INFO_DIRNAME
    if not loose:
        if existing.is_dir():
            shutil.copytree(existing, target, dirs_exist_ok=True, ignore=_private_among)
        return
    target.mkdir(exist_ok=True)
    if has_content(existing):
        shutil.copytree(existing, target / ADDITIONAL_INFO_DIRNAME, dirs_exist_ok=True, ignore=_private_among)
    for entry in loose:
        if entry.is_dir():
            shutil.copytree(entry, target / entry.name, dirs_exist_ok=True, ignore=_private_among)
        else:
            shutil.copy2(entry, target / entry.name)


def _outside_splits(root: Path) -> list[str]:
    """What is in images/ and labels/ besides the splits, which is not published.

    Args:
        root: The root of the dataset.

    Returns:
        Their paths, folders ending in ``/``. The caches Ultralytics writes are not told.
    """
    splits = {*REQUIRED_SPLITS, *OPTIONAL_SPLITS}
    return [
        f"{dirname}/{entry.name}{'/' if entry.is_dir() else ''}"
        for dirname in (IMAGES_DIRNAME, LABELS_DIRNAME)
        if (root / dirname).is_dir()
        for entry in sorted((root / dirname).iterdir())
        if not (entry.name in splits and entry.is_dir()) and not _is_private(entry.name) and entry.suffix != ".cache"
    ]


def _identifier_warnings(directory: Path) -> list[str]:
    """Warnings about an ORCID or a ROR of data.yaml that is not one, which is left out of what is published.

    Args:
        directory: The folder of the dataset.

    Returns:
        One text each.
    """
    authors = _load_data_yaml(directory).get("authors")
    warnings = []
    for entry in authors if isinstance(authors, list) else []:
        for key, check in _AUTHOR_IDS.items():
            if isinstance(entry, dict) and entry.get(key):
                try:
                    check(str(entry[key]))
                except ValueError as exc:
                    warnings.append(f"The {key.upper()} of {entry.get('name') or 'an author'} is left out: {exc}.")
    return warnings


def _section_warnings(directory: Path) -> list[str]:
    """Warnings about the documentation sections of data.yaml that are left out because something in them is not valid.

    Args:
        directory: The folder of the dataset.

    Returns:
        One text for each section.
    """
    wrong: dict[str, list[str]] = {}
    for problem in documentation.problems(_load_data_yaml(directory)):
        wrong.setdefault(problem.split(":", 1)[0].split(".", 1)[0], []).append(problem)
    return [
        f"The {section} section of data.yaml is left out of what is published, all of it: {'; '.join(found)}."
        for section, found in wrong.items()
    ]


def source_conflicts(directory: Path) -> list[str]:
    """Warnings about what is not published where or as it was found.

    Args:
        directory: The folder of the dataset.

    Returns:
        One text each.
    """
    root = dataset_root(directory)
    own_metadata_json = root.resolve() == directory.resolve()
    warnings = []
    loose = _loose_extras(root, own_metadata_json=own_metadata_json)
    if loose:
        warnings.append(
            f"{', '.join(f'{e.name}/' if e.is_dir() else e.name for e in loose)} will be published inside "
            f"{ADDITIONAL_INFO_DIRNAME}/ (not in the dataset's root)."
        )
        if has_content(root / ADDITIONAL_INFO_DIRNAME):
            warnings.append(
                f"The dataset's own {ADDITIONAL_INFO_DIRNAME}/ will be published as "
                f"{ADDITIONAL_INFO_DIRNAME}/{ADDITIONAL_INFO_DIRNAME}/."
            )
    warnings.extend(_identifier_warnings(directory))
    warnings.extend(_section_warnings(directory))
    if outside := _outside_splits(root):
        warnings.append(
            f"{', '.join(outside)} will not be published: only the train, val and test folders of "
            f"{IMAGES_DIRNAME}/ and {LABELS_DIRNAME}/ are."
        )
    for split in [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]:
        if (root / IMAGES_DIRNAME / split / HF_METADATA_JSONL).is_file():
            warnings.append(
                f"{IMAGES_DIRNAME}/{split}/{HF_METADATA_JSONL} already exists — the Hugging Face Hub export "
                f"generates its own; the original is kept as SOURCE_{HF_METADATA_JSONL}."
            )
    if root != directory and _data_yaml_path(root).is_file():
        try:
            changed = yaml.safe_load(_data_yaml_path(root).read_text(encoding="utf-8")) != _load_data_yaml(directory)
        except (yaml.YAMLError, OSError, RuntimeError):
            changed = False
        if changed:
            warnings.append(
                "data.yaml will be published with the metadata edited in the wizard (title, authors, license...); "
                "your original file is not modified, but YAML comments are lost in the published copy."
            )
    return warnings


def _read_utf8(path: Path) -> str:
    """The text of a file of a dataset.

    Args:
        path: The file.

    Returns:
        Its text.

    Raises:
        InvalidProduct: it is not UTF-8.
    """
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as exc:
        raise InvalidProduct(f"{path} is not UTF-8 text: save it as UTF-8.") from exc


def _load_data_yaml(directory: Path) -> dict:
    """Reads data.yaml.

    Args:
        directory: The folder of the dataset.

    Returns:
        Its mapping.

    Raises:
        InvalidProduct: it is not there, not YAML or not a mapping.
    """
    path = _data_yaml_path(directory)
    if not path.is_file():
        raise InvalidProduct(f"{path} not found — a YOLO dataset needs a data.yaml at its root.")
    try:
        data = load_card_yaml(_read_utf8(path)) or {}
    except yaml.YAMLError as exc:
        raise InvalidProduct(f"{path} is not valid YAML: {exc}") from exc
    if not isinstance(data, dict):
        raise InvalidProduct(f"{path} must contain a YAML mapping at the top level.")
    return data


def _error_message(error: ErrorDetails) -> str:
    # Pydantic prefixes every message raised from a custom validator.
    """The message of a Pydantic error, without its prefix.

    Args:
        error: The error.

    Returns:
        The text.
    """
    return error["msg"].removeprefix("Value error, ")


def _format_validation_error(exc: ValidationError) -> str:
    """The errors of a validation in one line.

    Args:
        exc: The failure.

    Returns:
        ``where: what``, joined.
    """
    return "; ".join(
        f"{'.'.join(str(part) for part in error['loc']) or '(root)'}: {_error_message(error)}" for error in exc.errors()
    )


def _stringify_scalar(value: Any) -> Any:
    """A number of YAML as text: ``version: 1.0`` is meant as text.

    Args:
        value: The value.

    Returns:
        It, as text if a number.

    Examples:
        >>> _stringify_scalar(1.0), _stringify_scalar(True), _stringify_scalar("a")
        ('1.0', True, 'a')
    """
    return str(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else value


YamlText = Annotated[Optional[str], BeforeValidator(_stringify_scalar)]


def _normalize_split_path(value: str) -> str:
    """A split path as it is compared.

    Args:
        value: As written.

    Returns:
        Without spaces or ``./``.

    Examples:
        >>> _normalize_split_path(" ./images/train/ ")
        'images/train'
    """
    return PurePosixPath(value.strip().removeprefix("./")).as_posix()


class YoloDataYaml(BaseModel):
    """The training-config part of data.yaml — what validate() enforces.
    Extra keys (Ultralytics' own optional ones, and this tool's metadata
    keys — see YoloMetadata) are allowed and ignored here."""

    model_config = ConfigDict(extra="allow")

    train: str
    val: str
    test: Optional[str] = None
    nc: Optional[NonNegativeInt] = None
    names: list[str] | dict[int, str]

    @field_validator("train", "val", "test")
    @classmethod
    def _split_path_follows_the_supported_layout(cls, value: Optional[str], info: ValidationInfo) -> Optional[str]:
        """Only the layout ``images/<split>`` is taken.

        Args:
            value: The path.
            info: Which split it is.

        Returns:
            It.

        Raises:
            ValueError: another layout.
        """
        if value is None:
            return None
        expected = f"{IMAGES_DIRNAME}/{info.field_name}"
        if _normalize_split_path(value) != expected:
            raise ValueError(
                f"must be {expected!r} — only the images/<split> layout is supported; the web app also takes the "
                f"<split>/images layout of Roboflow and arranges it (got {value!r})"
            )
        return value

    @field_validator("names")
    @classmethod
    def _names_as_an_ordered_list(cls, value: list[str] | dict[int, str]) -> list[str]:
        """The classes as a list.

        Args:
            value: A list, or a mapping by class id.

        Returns:
            The names in order.

        Raises:
            ValueError: ids not consecutive from 0, or no class.
        """
        if isinstance(value, dict):
            if sorted(value) != list(range(len(value))):
                raise ValueError("a names mapping must use consecutive class ids starting at 0")
            value = [value[key] for key in sorted(value)]
        if not value:
            raise ValueError("must list at least one class")
        return value

    @model_validator(mode="after")
    def _nc_matches_names(self) -> "YoloDataYaml":
        """``nc``, if given, is the number of names.

        Returns:
            The config.

        Raises:
            ValueError: they differ.
        """
        if self.nc is not None and self.nc != len(self.names):
            raise ValueError(f"nc is {self.nc} but names lists {len(self.names)} classes")
        return self

    @property
    def num_classes(self) -> int:
        """How many classes there are."""
        return len(self.names)


class YoloLicense(BaseModel):
    """The ``license`` of data.yaml as a mapping."""
    model_config = ConfigDict(str_strip_whitespace=True)

    id: Optional[str] = None
    name: Optional[str] = None
    url: str = ""

    @model_validator(mode="after")
    def _needs_an_id_or_name(self) -> "YoloLicense":
        """A licence needs an id or a name.

        Returns:
            The licence.

        Raises:
            ValueError: neither.
        """
        if not (self.id or self.name):
            raise ValueError("a license mapping needs at least an 'id' or 'name'")
        return self


class YoloAuthor(BaseModel):
    """An author of data.yaml: a ``name``, or the ``given_names`` and the ``family_names`` apart (both).

    Examples:
        >>> YoloAuthor.model_validate({"given_names": "Ana María", "family_names": "López Pérez"}).name
        'Ana María López Pérez'
        >>> YoloAuthor.model_validate({"name": "Jane Doe"}).given_names is None
        True
        >>> YoloAuthor.model_validate({"name": "Jane Doe", "family_names": "Doe"}).family_names is None
        True
    """
    model_config = ConfigDict(str_strip_whitespace=True)

    name: YamlText = None
    given_names: YamlText = None
    family_names: YamlText = None
    affiliation: YamlText = None
    orcid: YamlText = None
    ror: YamlText = None

    @model_validator(mode="after")
    def _a_name(self) -> "YoloAuthor":
        """The names apart count only when both are there; a person has a name, written or made from them.

        Raises:
            ValueError: no name and no pair of names.
        """
        if not (self.given_names and self.family_names):
            self.given_names = self.family_names = None
        if not self.name and self.given_names:
            self.name = f"{self.given_names} {self.family_names}"
        if not self.name:
            raise ValueError("an author needs a name, or its given and family names")
        return self

    @field_validator("ror")
    @classmethod
    def _a_ror_id(cls, value: str | None) -> str | None:
        """Checks the ROR identifier and keeps it without the address of ror.org.

        Args:
            value: What was written.

        Returns:
            The identifier, or None.

        Raises:
            ValueError: it is not a ROR identifier.
        """
        return normalize_ror(value) if value else None

    @field_validator("orcid")
    @classmethod
    def _an_orcid_id(cls, value: str | None) -> str | None:
        """Checks the ORCID iD and keeps it without the address of orcid.org.

        Args:
            value: What was written.

        Returns:
            The iD, or None.

        Raises:
            ValueError: it is not an ORCID iD.
        """
        return normalize_orcid(value) if value else None


class YoloPublisher(BaseModel):
    """Same shape as metadata.json's own "publisher" (product.
    ProductPublisher): a CFF entity, rendered inside CITATION.cff's
    preferred-citation (see common.write_citation)."""

    model_config = ConfigDict(str_strip_whitespace=True)

    name: Annotated[str, Field(min_length=1)]
    website: Optional[str] = None
    email: Optional[str] = None


NonBlankText = Annotated[str, Field(min_length=1)]


class YoloMetadata(BaseModel):
    """This tool's own optional metadata keys in data.yaml — parsed
    best-effort by extract_metadata (see its own docstring), never by
    validate()."""

    model_config = ConfigDict(extra="ignore")

    title: YamlText = None
    description: YamlText = None
    version: YamlText = None
    homepage: YamlText = None
    funding: YamlText = None
    acknowledgements: YamlText = None
    keywords: Annotated[list[str], BeforeValidator(normalize_keywords)] = Field(default_factory=list)


def _resolve_publisher(value) -> Optional[dict]:
    """The publisher of data.yaml.

    Args:
        value: What the key holds.

    Returns:
        It, or None if not valid.

    Examples:
        >>> _resolve_publisher({"name": "UHU", "website": "https://uhu.es"}), _resolve_publisher("UHU")
        ({'name': 'UHU', 'website': 'https://uhu.es'}, None)
    """
    try:
        return YoloPublisher.model_validate(value).model_dump(exclude_none=True)
    except ValidationError:
        return None


def _resolve_copyright_holders(value) -> list[str]:
    """The names of the key ``copyright_holders``.

    Args:
        value: What the key holds.

    Returns:
        The texts that are not blank.

    Examples:
        >>> _resolve_copyright_holders([" UHU ", 3, ""])
        ['UHU']
    """
    return [name.strip() for name in value if isinstance(name, str) and name.strip()] if isinstance(value, list) else []


def parse_data_yaml(directory: Path) -> YoloDataYaml:
    """Reads and validates the training config of data.yaml.

    Args:
        directory: The folder of the dataset.

    Returns:
        It.

    Raises:
        InvalidProduct: it is not valid.
    """
    data = _load_data_yaml(directory)
    try:
        return YoloDataYaml.model_validate(data)
    except ValidationError as exc:
        raise InvalidProduct(
            f"{_data_yaml_path(directory)} is not a valid YOLO config: {_format_validation_error(exc)}"
        ) from exc


def _resolve_license(value) -> dict:
    """The licence of data.yaml, a text (its id) or a mapping.

    Args:
        value: What the key holds.

    Returns:
        ``id``, ``name`` and ``url``.

    Raises:
        InvalidProduct: there is no real one.

    Examples:
        >>> _resolve_license("CC-BY-4.0")
        {'id': 'CC-BY-4.0', 'name': 'CC-BY-4.0', 'url': ''}
    """
    if isinstance(value, str):
        value = {"id": value.strip()} if value.strip() else None
    try:
        license_info = YoloLicense.model_validate(value)
    except ValidationError as exc:
        raise InvalidProduct(
            "data.yaml has no real 'license' (string id, or a {id, name, url} mapping) — "
            f"add one before publishing. ({_format_validation_error(exc)})"
        ) from exc
    license_id = license_info.id or license_info.name
    return {"id": license_id, "name": license_info.name or license_id, "url": license_info.url}


def _is_valid_id(value: Any, check: Callable[[str], str]) -> bool:
    """Whether an identifier of an author can be published.

    Args:
        value: What data.yaml holds; nothing is valid.
        check: Reads it, and raises ValueError if it is not one.

    Returns:
        True when so.
    """
    if not value:
        return True
    try:
        check(str(value))
    except ValueError:
        return False
    return True


def _resolve_authors(value) -> list:
    """The authors of data.yaml; a malformed one is skipped.

    Args:
        value: What the key holds.

    Returns:
        ``name`` and ``affiliation`` of each.

    Raises:
        InvalidProduct: none is usable.
    """
    authors = []
    for entry in value if isinstance(value, list) else []:
        try:
            author = YoloAuthor.model_validate(entry)
        except ValidationError:
            try:  # an ORCID or a ROR that is not one is left out; the author is not (source_conflicts says so)
                author = YoloAuthor.model_validate({
                    **entry, **{key: None for key, check in _AUTHOR_IDS.items() if not _is_valid_id(entry.get(key), check)},
                })
            except (ValidationError, TypeError):
                continue
        authors.append({
            "name": author.name, "affiliation": author.affiliation or "",
            **({"given_names": author.given_names, "family_names": author.family_names} if author.given_names else {}),
            **({"orcid": author.orcid} if author.orcid else {}), **({"ror": author.ror} if author.ror else {}),
        })
    if authors:
        return authors
    raise InvalidProduct("data.yaml has no 'authors' entry with a 'name' (or its 'given_names' and 'family_names') — add at least one before publishing.")


NormalizedCoord = Annotated[float, Field(ge=0.0, le=1.0)]


class YoloLabelLine(BaseModel):
    """One line of a YOLO label file: `class x_center y_center width height`
    (detection) or `class x1 y1 x2 y2 x3 y3 ...` (segmentation polygon),
    every coordinate normalized to [0, 1]. The class id's upper bound (nc)
    comes from the validation context."""

    class_id: NonNegativeInt
    coords: list[NormalizedCoord]

    @field_validator("class_id")
    @classmethod
    def _class_id_within_nc(cls, value: int, info: ValidationInfo) -> int:
        """A class id is one of those declared, when the context says how many.

        Args:
            value: The id.
            info: Holds ``num_classes``.

        Returns:
            It.

        Raises:
            ValueError: out of range.
        """
        num_classes = (info.context or {}).get("num_classes")
        if num_classes is not None and value >= num_classes:
            raise ValueError(f"class id {value} is out of range — data.yaml defines {num_classes} classes")
        return value

    @field_validator("coords")
    @classmethod
    def _bbox_or_polygon(cls, value: list[float]) -> list[float]:
        """The coordinates are a box or a polygon.

        Args:
            value: The coordinates.

        Returns:
            Them.

        Raises:
            ValueError: neither 4 values nor an even number of at least 6.
        """
        if len(value) == 4 or (len(value) >= 6 and len(value) % 2 == 0):
            return value
        raise ValueError(
            f"expected 4 values (x y w h) or an even number >= 6 (polygon), got {len(value)}"
        )


_LABEL_FILE_ADAPTER = TypeAdapter(list[YoloLabelLine])


def _label_rows(label_path: Path) -> tuple[list[int], list[dict]]:
    """The lines of a label file that say something.

    Args:
        label_path: The file.

    Returns:
        Their numbers, and class and coordinates of each.
    """
    line_numbers, rows = [], []
    for number, line in enumerate(_read_utf8(label_path).splitlines(), start=1):
        tokens = line.split()
        if tokens:
            line_numbers.append(number)
            rows.append({"class_id": tokens[0], "coords": tokens[1:]})
    return line_numbers, rows


def _split_files(split_dir: Path, *, suffixes: set[str]) -> dict[PurePosixPath, Path]:
    """The files of a split with some suffixes.

    Args:
        split_dir: The folder.
        suffixes: The suffixes.

    Returns:
        By their path without suffix, which an image and its label share.
    """
    if not split_dir.is_dir():
        return {}
    return {
        PurePosixPath(path.relative_to(split_dir).with_suffix("").as_posix()): path
        for path in split_dir.rglob("*")
        if path.is_file() and path.suffix.lower() in suffixes and not _hidden_in(path, split_dir)
    }


def _hidden_in(path: Path, directory: Path) -> bool:
    """Whether a file of a folder is private, or is inside a private folder of it.

    Args:
        path: The file.
        directory: The folder.

    Returns:
        True when so.
    """
    return any(_is_private(part) for part in path.relative_to(directory).parts)


def _image_files(split_dir: Path) -> list[tuple[PurePosixPath, Path]]:
    """Every image of a split, with the path its label would have: two that differ only in the suffix share it.

    Args:
        split_dir: The folder.

    Returns:
        (path without suffix, image), sorted by the image.
    """
    return [
        (PurePosixPath(path.relative_to(split_dir).with_suffix("").as_posix()), path)
        for path in sorted(split_dir.rglob("*"))
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES and not _hidden_in(path, split_dir)
    ]


def _summarize(problems: list[str]) -> str:
    """A list of problems, the first ones told and the rest counted.

    Args:
        problems: The problems.

    Returns:
        The text.
    """
    shown = problems[:MAX_REPORTED_PROBLEMS]
    rest = len(problems) - len(shown)
    return "\n  - " + "\n  - ".join(shown) + (f"\n  ... and {rest} more" if rest else "")


def _validate_labels(
    dataset_root: Path, config: YoloDataYaml, images_by_split: dict[str, dict], *, enforce_class_range: bool = True,
) -> list[str]:
    """Checks every line of the label files.

    Args:
        dataset_root: The root of the dataset.
        config: Its config.
        images_by_split: The images of each split.
        enforce_class_range: Refuse a class id that is not declared.

    Returns:
        The warnings: images without label, labels without image.

    Raises:
        InvalidProduct: a line is not valid.
    """
    labels_root = dataset_root / LABELS_DIRNAME
    if not labels_root.is_dir():
        return []
    problems: list[str] = []
    unlabeled_images, orphan_labels = 0, 0
    # The splits with no images too: their label files are published like the rest.
    for split in [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]:
        images = images_by_split.get(split, {})
        labels = _split_files(labels_root / split, suffixes={".txt"})
        unlabeled_images += len(images.keys() - labels.keys())
        orphan_labels += len(labels.keys() - images.keys())
        for label_path in labels.values():
            line_numbers, rows = _label_rows(label_path)
            try:
                _LABEL_FILE_ADAPTER.validate_python(rows, context={"num_classes": config.num_classes if enforce_class_range else None})
            except ValidationError as exc:
                rel = label_path.relative_to(dataset_root).as_posix()
                for error in exc.errors():
                    row_index, *field = error["loc"]
                    where = ".".join(str(part) for part in field)
                    problems.append(f"{rel}:{line_numbers[int(row_index)]} ({where}): {_error_message(error)}")
    if problems:
        raise InvalidProduct(f"{len(problems)} invalid label line(s) under {labels_root}:{_summarize(problems)}")
    warnings = []
    if unlabeled_images:
        warnings.append(
            f"{unlabeled_images} image(s) under {dataset_root / IMAGES_DIRNAME} have no label file — "
            "fine if they're meant as background images."
        )
    if orphan_labels:
        warnings.append(f"{orphan_labels} label file(s) under {labels_root} have no matching image.")
    return warnings


class YoloSourcePointer(BaseModel):
    """Contents of SOURCE_POINTER_FILENAME."""

    root: Path

    @field_validator("root")
    @classmethod
    def _an_existing_absolute_directory(cls, value: Path) -> Path:
        """The pointer names a folder that is there.

        Args:
            value: The path.

        Returns:
            It.

        Raises:
            ValueError: not absolute or not a folder.
        """
        if not value.is_absolute() or not value.is_dir():
            raise ValueError(f"{value} is not an existing absolute directory")
        return value


def dataset_root(directory: Path) -> Path:
    """Where the images and labels of a folder really are: the folder itself, unless it is a working copy.

    Args:
        directory: The folder of the dataset.

    Returns:
        The root.

    Raises:
        InvalidProduct: the pointer is not valid.
    """
    pointer_path = directory / SOURCE_POINTER_FILENAME
    if not pointer_path.is_file():
        return directory
    try:
        return YoloSourcePointer.model_validate_json(pointer_path.read_text(encoding="utf-8")).root
    except ValidationError as exc:
        raise InvalidProduct(f"{pointer_path} is invalid: {_format_validation_error(exc)}") from exc


# The folders of each split when a dataset is written as ``<split>/images`` and ``<split>/labels``, the layout
# Roboflow exports, which names the validation split ``valid``.
_SPLIT_FOLDER_NAMES = {"train": ["train"], "val": ["val", "valid"], "test": ["test"]}


def split_first_layout(source_dir: Path) -> dict[str, str]:
    """The folder of each split when a dataset is written as ``<split>/images``, as Roboflow exports it.

    Args:
        source_dir: The dataset.

    Returns:
        The folder name of each split there is; nothing when the dataset has an ``images/`` folder of its own, or no split
        written so.

    Raises:
        InvalidProduct: a split is in two folders, such as ``val/`` and ``valid/``.
    """
    if (source_dir / IMAGES_DIRNAME).is_dir():
        return {}
    found: dict[str, str] = {}
    for split, names in _SPLIT_FOLDER_NAMES.items():
        present = [name for name in names if (source_dir / name / IMAGES_DIRNAME).is_dir()]
        if len(present) > 1:
            raise InvalidProduct(f"{' and '.join(f'{name}/' for name in present)} both hold images of the {split} split: keep one.")
        if present:
            found[split] = present[0]
    return found


# In a working copy whose files are links, where they point: private, so it is never published.
LINKED_SOURCE_FILENAME = ".linked-source"


def refuse_links_out(directory: Path) -> None:
    """A link is followed when a dataset is published, so one may only point at a file of the dataset that is published too.

    Args:
        directory: The folder of the dataset.

    Raises:
        InvalidProduct: a link points anywhere else, as at a private file of this computer.
    """
    root = directory.resolve()
    allowed = [root]
    marker = directory / LINKED_SOURCE_FILENAME
    if marker.is_file():
        allowed.append(Path(marker.read_text(encoding="utf-8")).resolve())
    for folder, folders, files in os.walk(directory):
        folders[:] = [name for name in folders if not _is_private(name)]
        for name in [*folders, *files]:
            path = Path(folder) / name
            if _is_private(name) or not path.is_symlink():
                continue
            target = path.resolve()
            if not any(target.is_relative_to(base) and not _hidden_in(target, base) for base in allowed):
                raise InvalidProduct(
                    f"{path.relative_to(directory)} is a link to something that is not published: put the file itself there.",
                )


def _link_or_symlink(source: str, target: str) -> str:
    """Hard links a file, or makes a symbolic link where it can't, as to another disk: a working copy never holds a second
    copy of the images.

    Args:
        source: The file.
        target: The new name.

    Returns:
        The target.
    """
    try:
        os.link(source, target)
    except OSError:
        os.symlink(os.path.abspath(source), target)
    return target


def _working_copy_by_split(source_dir: Path, working_dir: Path, layout: dict[str, str]) -> Path:
    """Arranges a ``<split>/images`` dataset as ``images/<split>`` in a working folder, linking its files.

    Args:
        source_dir: The dataset.
        working_dir: The working folder, of this session only: what an earlier attempt left there goes.
        layout: The folder of each split (see ``split_first_layout``).

    Returns:
        The working folder.

    Raises:
        InvalidProduct: the folders are one inside the other.
    """
    source, target = source_dir.resolve(), working_dir.resolve()
    if source == target or source in target.parents or target in source.parents:
        raise InvalidProduct(f"The working folder {working_dir} cannot be the dataset or inside it.")
    shutil.rmtree(working_dir, ignore_errors=True)
    working_dir.mkdir(parents=True)
    (working_dir / LINKED_SOURCE_FILENAME).write_text(str(source), encoding="utf-8")
    for split, folder in layout.items():
        for kind in (IMAGES_DIRNAME, LABELS_DIRNAME):
            if (source_dir / folder / kind).is_dir():
                shutil.copytree(
                    source_dir / folder / kind, working_dir / kind / split, copy_function=_link_or_symlink, ignore=_private_among,
                    dirs_exist_ok=True,
                )
    taken = {*layout.values(), DATA_YAML_FILENAME, SOURCE_POINTER_FILENAME}
    for entry in sorted(source_dir.iterdir()):
        if entry.name in taken or _is_private(entry.name):
            continue
        if entry.is_dir():
            shutil.copytree(entry, working_dir / entry.name, copy_function=_link_or_symlink, ignore=_private_among)
        else:
            _link_or_symlink(str(entry), str(working_dir / entry.name))
    config = _load_data_yaml(source_dir)
    for split in _SPLIT_FOLDER_NAMES:
        if split in layout:
            config[split] = f"{IMAGES_DIRNAME}/{split}"
        else:
            config.pop(split, None)
    config.pop("path", None)
    _data_yaml_path(working_dir).write_text(yaml.safe_dump(config, sort_keys=False, allow_unicode=True), encoding="utf-8")
    return working_dir


def create_working_copy(source_dir: Path, working_dir: Path) -> Path:
    """Copies only data.yaml into a working folder, with a pointer to the dataset for its images and labels.

    So the web app never edits the user's files. data.yaml is copied anew each time, to take up changes of the original.

    A dataset written as ``<split>/images`` (Roboflow) is arranged as ``images/<split>`` there instead, its files linked, and
    its data.yaml says so.

    Args:
        source_dir: The dataset.
        working_dir: The working folder.

    Returns:
        The working folder.

    Raises:
        InvalidProduct: there is no folder or no data.yaml, or a split is in two folders.
    """
    if not source_dir.is_dir():
        raise InvalidProduct(f"{source_dir} does not exist or is not a directory.")
    source_yaml = _data_yaml_path(source_dir)
    if not source_yaml.is_file():
        raise InvalidProduct(f"{source_yaml} not found — a YOLO dataset needs a data.yaml at its root.")
    refuse_links_out(source_dir)
    if layout := split_first_layout(source_dir):
        return _working_copy_by_split(source_dir, working_dir, layout)
    working_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source_yaml, _data_yaml_path(working_dir))
    pointer = YoloSourcePointer(root=source_dir.resolve())
    (working_dir / SOURCE_POINTER_FILENAME).write_text(pointer.model_dump_json(), encoding="utf-8")
    return working_dir


def check_dataset(directory: Path) -> list[str]:
    """Validates a dataset.

    Args:
        directory: The folder of the dataset.

    Returns:
        Its warnings: what is worth showing and does not stop publishing.

    Raises:
        InvalidProduct: it cannot be published.
    """
    refuse_credentials(_data_yaml_path(directory))
    config = parse_data_yaml(directory)
    root = dataset_root(directory)
    refuse_links_out(root)

    images_dir = root / IMAGES_DIRNAME
    if not images_dir.is_dir():
        raise InvalidProduct(f"{images_dir} not found — a YOLO dataset needs an images/ directory.")

    warnings = []
    images_by_split = {}
    for split in [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]:
        split_dir = images_dir / split
        images = _split_files(split_dir, suffixes=IMAGE_SUFFIXES)
        if split in REQUIRED_SPLITS and not images:
            raise InvalidProduct(
                f"{split_dir} is missing or has no images — a YOLO dataset needs at least one image "
                f"({', '.join(sorted(IMAGE_SUFFIXES))}) in images/{split}/."
            )
        if split == "test" and config.test and not images:
            # Only needed when evaluating on the test split — not a reason
            # to block publishing.
            warnings.append(f"data.yaml declares a 'test' split, but {split_dir} has no images.")
        if images:
            images_by_split[split] = images
        other_files = sum(
            1 for path in split_dir.rglob("*")
            if path.is_file() and path.suffix.lower() not in IMAGE_SUFFIXES and not _hidden_in(path, split_dir)
        ) if split_dir.is_dir() else 0
        if other_files:
            warnings.append(f"{other_files} non-image file(s) under {split_dir} will be published as-is.")

    return [*warnings, *source_conflicts(directory), *_validate_labels(root, config, images_by_split)]


def _parse_ignoring_nc(directory: Path) -> tuple[YoloDataYaml, str | None]:
    """``parse_data_yaml``, but an ``nc`` that disagrees with ``names`` does not fail the whole file, so the other checks can run.

    Args:
        directory: The folder of the dataset.

    Returns:
        The config, and a message about ``nc`` or None.

    Raises:
        InvalidProduct: it is not valid for another reason.
    """
    try:
        return parse_data_yaml(directory), None
    except RuntimeError as first:
        data = _load_data_yaml(directory)
        try:
            config = YoloDataYaml.model_validate({**data, "nc": None})
        except ValidationError:
            raise first from None
        return config, f"nc is {data.get('nc')} but names lists {config.num_classes} classes."


def _check(check: str, label: str, ok: bool, message: str) -> dict:
    """A record of a structural check.

    Args:
        check: Its id.
        label: What it checks.
        ok: Whether it holds.
        message: What was found.

    Returns:
        The record.
    """
    return {"check": check, "label": label, "ok": ok, "message": message}


def structure_checks(directory: Path) -> list[dict]:
    """Each structural requirement of a YOLO dataset and how it stands, where ``check_dataset`` stops at the first problem.

    One that cannot be told because an earlier one failed is not ok, and says so.

    Args:
        directory: The folder of the dataset.

    Returns:
        ``{"check", "label", "ok", "message"}`` each.
    """
    labels = {
        "data_yaml": "data.yaml found and readable",
        "config": "Splits and class names in data.yaml",
        "classes": "nc matches the declared classes",
        "images": "Images in the splits",
        "labels": "Label files well formed",
    }
    checks: list[dict] = []

    def blocked(after: str) -> None:
        """Marks the requirements left as not checked.

        Args:
            after: The one that failed.
        """
        for check in list(labels)[len(checks):]:
            checks.append(_check(check, labels[check], False, f"Not checked: {labels[after]} failed."))

    try:
        _load_data_yaml(directory)
    except RuntimeError as exc:
        checks.append(_check("data_yaml", labels["data_yaml"], False, str(exc)))
        blocked("data_yaml")
        return checks
    checks.append(_check("data_yaml", labels["data_yaml"], True, "data.yaml found and valid YAML."))

    try:
        config, nc_error = _parse_ignoring_nc(directory)
        root = dataset_root(directory)
    except RuntimeError as exc:
        checks.append(_check("config", labels["config"], False, str(exc)))
        blocked("config")
        return checks
    splits = [s for s in (*REQUIRED_SPLITS, *OPTIONAL_SPLITS) if s != "test" or config.test]
    checks.append(_check(
        "config", labels["config"], True,
        f"{', '.join(splits)} point to {IMAGES_DIRNAME}/<split>; {config.num_classes} class name{'s' if config.num_classes != 1 else ''}.",
    ))
    if nc_error:
        checks.append(_check("classes", labels["classes"], False, nc_error))
    elif config.nc is None:
        checks.append(_check("classes", labels["classes"], True, f"data.yaml has no nc; it declares {config.num_classes} classes."))
    else:
        checks.append(_check("classes", labels["classes"], True, f"nc is {config.nc} and {config.num_classes} classes are declared."))

    images_by_split: dict[str, dict] = {}
    missing = []
    for split in [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]:
        images = _split_files(root / IMAGES_DIRNAME / split, suffixes=IMAGE_SUFFIXES)
        if images:
            images_by_split[split] = images
        elif split in REQUIRED_SPLITS or (split == "test" and config.test):
            missing.append(split)
    if missing:
        checks.append(_check(
            "images", labels["images"], False,
            f"No images in {', '.join(f'{IMAGES_DIRNAME}/{s}' for s in missing)} — a YOLO dataset needs at least one image "
            f"({', '.join(sorted(IMAGE_SUFFIXES))}) in each of its splits.",
        ))
    else:
        checks.append(_check(
            "images", labels["images"], True,
            " · ".join(f"{split}: {len(images):,}" for split, images in images_by_split.items()) + " images.",
        ))

    if not (root / LABELS_DIRNAME).is_dir():
        checks.append(_check("labels", labels["labels"], True, f"There is no {LABELS_DIRNAME}/ folder: every image is a background image."))
    else:
        try:
            _validate_labels(root, config, images_by_split, enforce_class_range=False)
        except RuntimeError as exc:
            checks.append(_check("labels", labels["labels"], False, str(exc)))
        else:
            label_files = sum(len(_split_files(root / LABELS_DIRNAME / s, suffixes={".txt"})) for s in images_by_split)
            checks.append(_check("labels", labels["labels"], True, f"{label_files:,} label files read, no problems."))
    return checks


# The deeper checks the wizard offers, each one looking over every image: {id: label}. See run_deep_checks.
DEEP_CHECKS = {
    "image_labels": "Every image has a label file",
    "orphan_labels": "Every label file has an image",
    "class_use": "Every declared class appears in the labels",
    "class_ids": "Every label uses a declared class",
    "split_leakage": "No image is in more than one split",
    "repeated_images": "No image is repeated inside a split",
    "near_duplicates": "No image has a look-alike in another split",
    "gps_images": "No image carries GPS coordinates",
}
MAX_LISTED_FAILURES = 1000
# Two images are look-alikes when their 64-bit difference hashes differ in at most this many bits.
NEAR_DUPLICATE_DISTANCE = 4
_HASH_BITS = 64
# The EXIF block of the position, and the tags of the latitude and the longitude in it.
_EXIF_GPS_IFD = 0x8825
_GPS_LATITUDE, _GPS_LONGITUDE = 2, 4


def _scan_class_use(root: Path, config: YoloDataYaml, splits: list[str]) -> tuple[list[int], list[str], int]:
    """How many boxes each declared class has, and the lines that use a class not declared.

    Args:
        root: The root of the dataset.
        config: The config.
        splits: The splits.

    Returns:
        The counts, those lines and how many label files were read.
    """
    counts = [0] * config.num_classes
    undeclared: list[str] = []
    read = 0
    for split in splits:
        for path in _split_files(root / LABELS_DIRNAME / split, suffixes={".txt"}).values():
            read += 1
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
                tokens = line.split()
                if not tokens or not tokens[0].isdigit():
                    continue
                class_id = int(tokens[0])
                if class_id < config.num_classes:
                    counts[class_id] += 1
                else:
                    undeclared.append(f"{path.relative_to(root).as_posix()}:{number} (class {class_id})")
    return counts, undeclared, read


def _split_images(root: Path, splits: list[str]) -> list[tuple[str, str, Path]]:
    """Every image of the dataset, in the order of the splits.

    Args:
        root: The root of the dataset.
        splits: The splits.

    Returns:
        (split, path relative to the root, image).
    """
    return [
        (split, image.relative_to(root).as_posix(), image)
        for split in splits
        for _, image in _image_files(root / IMAGES_DIRNAME / split)
    ]


def _difference_hash(path: Path) -> Optional[int]:
    """What an image looks like, in 64 bits: whether each pixel of a 9 by 8 grayscale version is brighter than its right neighbour.

    The same photo resized, recompressed or with its brightness changed gets nearly the same bits; a different one does not (a rotated or cropped one may not).

    Args:
        path: The image.

    Returns:
        The hash, or None if the image cannot be read.
    """
    try:
        with Image.open(path) as picture:
            picture.draft("L", (64, 64))  # a JPEG is decoded at a fraction of its size
            pixels = picture.convert("L").resize((9, 8), Image.Resampling.LANCZOS).tobytes()
    except (OSError, ValueError, Image.DecompressionBombError):
        return None
    value = 0
    for row in range(8):
        for column in range(8):
            value = (value << 1) | (pixels[row * 9 + column] > pixels[row * 9 + column + 1])
    return value


def _has_gps(path: Path) -> Optional[bool]:
    """Whether the EXIF or XMP data of an image says where it was taken, with a latitude or a longitude.

    Only the header of the file is read, not the pixels.

    Args:
        path: The image.

    Returns:
        True or False, or None if the image cannot be read.
    """
    try:
        with Image.open(path) as picture:
            position = picture.getexif().get_ifd(_EXIF_GPS_IFD)
            xmp = [picture.info.get(key) for key in ("xmp", "XML:com.adobe.xmp")]
    except (OSError, ValueError, SyntaxError, KeyError, struct.error, Image.DecompressionBombError):
        return None
    in_xmp = any(b"GPSLatitude" in (text.encode() if isinstance(text, str) else text) for text in xmp if text)
    return in_xmp or _GPS_LATITUDE in position or _GPS_LONGITUDE in position


def _run_gps_check(root: Path, splits: list[str], *, removing: bool = False) -> dict:
    """The check that no image has the position where it was taken in its EXIF data.

    Args:
        root: The root of the dataset.
        splits: The splits.
        removing: Whether the position is removed from what is published, so that finding one is no failure.

    Returns:
        The record of the check.
    """
    images = _split_images(root, splits)
    located = []
    unreadable = 0
    for _, relative, image in images:
        found = _has_gps(image)
        if found is None:
            unreadable += 1
        elif found:
            located.append(relative)
    unchecked = f" {unreadable:,} image(s) could not be read, so it is not known whether they have a position." if unreadable else ""
    if removing:
        stops = f" {unreadable:,} image(s) could not be read: publishing stops at them." if unreadable else ""
        return _deep_result(
            "gps_images", not unreadable,
            f"{len(located):,} of {len(images):,} image(s) carry GPS coordinates, which will be removed from the published copies.{stops}",
            [], "",
        )
    return _deep_result(
        "gps_images", not located and not unreadable,
        (f"No image carries GPS coordinates ({len(images):,} images read)." if not unreadable
         else f"No GPS coordinates found in the {len(images) - unreadable:,} image(s) read.{unchecked}") if not located
        else f"{len(located):,} of {len(images):,} image(s) carry GPS coordinates in their EXIF or XMP data, which tell where the photo was taken "
             f"and would be published with it.{unchecked}",
        located, "Has a GPS latitude or longitude in its EXIF or XMP data.",
    )


def _near_twins(images: list[tuple[str, str, str, int]], distance: int = NEAR_DUPLICATE_DISTANCE) -> dict[str, tuple[str, int]]:
    """For each image, the closest look-alike in another split that is not an exact copy of it.

    Hashes that differ in at most ``distance`` bits share at least one of ``distance + 1`` pieces of the hash, so only the
    hashes that share a piece are compared.

    Args:
        images: (split, path, SHA-256, difference hash) of each image.
        distance: The most bits two look-alike hashes differ in.

    Returns:
        By path, the path of the look-alike and how many bits differ.

    Examples:
        >>> sorted(_near_twins([("train", "a", "x", 0b1111), ("val", "b", "y", 0b1110), ("val", "c", "z", 1 << 40)]).items())
        [('a', ('b', 1)), ('b', ('a', 1))]
        >>> _near_twins([("train", "a", "x", 5), ("val", "b", "x", 5)])  # the same content is not a look-alike
        {}
    """
    groups: dict[int, list[tuple[str, str, str]]] = {}
    for split, path, content, value in images:
        groups.setdefault(value, []).append((split, path, content))
    pieces = distance + 1
    bounds = [(_HASH_BITS * k // pieces, _HASH_BITS * (k + 1) // pieces) for k in range(pieces)]
    buckets: dict[tuple[int, int], list[int]] = {}
    for value in groups:
        for k, (low, high) in enumerate(bounds):
            buckets.setdefault((k, (value >> low) & ((1 << (high - low)) - 1)), []).append(value)
    neighbours: dict[int, set[int]] = {value: {value} for value in groups}
    for bucket in buckets.values():
        for index, first in enumerate(bucket):
            for second in bucket[index + 1:]:
                if (first ^ second).bit_count() <= distance:
                    neighbours[first].add(second)
                    neighbours[second].add(first)
    twins: dict[str, tuple[str, int]] = {}
    for value, members in groups.items():
        for other in neighbours[value]:
            bits = (value ^ other).bit_count()
            for split, path, content in members:
                for other_split, other_path, other_content in groups[other]:
                    if other_split != split and other_content != content and (path not in twins or bits < twins[path][1]):
                        twins[path] = (other_path, bits)
                        break
    return twins


def _deep_result(check: str, ok: bool, message: str, failures: list[str], failure_message: str) -> dict:
    """The record of a deeper check.

    Args:
        check: Its id.
        ok: Whether it holds.
        message: What was found.
        failures: What failed.
        failure_message: What is wrong with each.

    Returns:
        The record, with at most ``MAX_LISTED_FAILURES`` failures and the total.
    """
    return {
        "check": check, "label": DEEP_CHECKS[check], "ok": ok, "message": message, "total": len(failures),
        "failures": failures[:MAX_LISTED_FAILURES], "truncated": len(failures) > MAX_LISTED_FAILURES,
        "failure_message": failure_message,
    }


def run_deep_checks(directory: Path, checks: list[str]) -> list[dict]:
    """Runs some deeper checks over the whole dataset.

    Args:
        directory: The folder of the dataset.
        checks: Ids of ``DEEP_CHECKS``.

    Returns:
        Per check: whether it holds, what was found and the failures listed.

    Raises:
        InvalidRequest: a check is not known.
        InvalidProduct: the dataset cannot be read.
    """
    unknown = [c for c in checks if c not in DEEP_CHECKS]
    if unknown:
        raise InvalidRequest(f"Unknown check(s): {', '.join(unknown)}.")
    config, _ = _parse_ignoring_nc(directory)
    root = dataset_root(directory)
    splits = [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]
    results = []
    if "image_labels" in checks or "orphan_labels" in checks:
        # Both only compare the names of the files of each split — none is opened.
        unlabeled: list[str] = []
        orphans: list[str] = []
        total_images = total_labels = 0
        for split in splits:
            images = _split_files(root / IMAGES_DIRNAME / split, suffixes=IMAGE_SUFFIXES)
            labels = _split_files(root / LABELS_DIRNAME / split, suffixes={".txt"})
            total_images += len(images)
            total_labels += len(labels)
            unlabeled += sorted(images[key].relative_to(root).as_posix() for key in images.keys() - labels.keys())
            orphans += sorted(labels[key].relative_to(root).as_posix() for key in labels.keys() - images.keys())
        if "image_labels" in checks:
            results.append(_deep_result(
                "image_labels", not unlabeled,
                f"All {total_images:,} images have a label file." if not unlabeled
                else f"{len(unlabeled):,} of {total_images:,} images have no label file (fine only if they are meant as background images).",
                unlabeled, "No label file.",
            ))
        if "orphan_labels" in checks:
            results.append(_deep_result(
                "orphan_labels", not orphans,
                f"All {total_labels:,} label files have an image." if not orphans
                else f"{len(orphans):,} of {total_labels:,} label files have no image.",
                orphans, "No image with this name in the same split.",
            ))
    if "class_use" in checks or "class_ids" in checks:
        counts, undeclared, read = _scan_class_use(root, config, splits)
        if "class_use" in checks:
            unused = [f"{name} (class {i})" for i, (name, n) in enumerate(zip(config.names, counts)) if n == 0]
            results.append(_deep_result(
                "class_use", not unused,
                f"All {config.num_classes} declared classes appear in the labels." if not unused
                else f"{len(unused)} of {config.num_classes} declared classes never appear in the {read:,} label files.",
                unused, "Declared in data.yaml but never used in the labels.",
            ))
        if "class_ids" in checks:
            results.append(_deep_result(
                "class_ids", not undeclared,
                f"Every label of the {read:,} label files uses a declared class." if not undeclared
                else f"{len(undeclared):,} label line(s) use a class that data.yaml does not declare.",
                undeclared, "Uses a class id that data.yaml does not declare.",
            ))
    if {"split_leakage", "repeated_images", "near_duplicates"} & set(checks):
        results += _run_content_checks(root, splits, checks)
    if "gps_images" in checks:
        results.append(_run_gps_check(root, splits, removing=removes_gps(directory)))
    return results


def _run_content_checks(root: Path, splits: list[str], checks: list[str]) -> list[dict]:
    """The checks that read every image: the same content in two splits or twice in one, and look-alikes between splits.

    Args:
        root: The root of the dataset.
        splits: The splits.
        checks: Ids of ``DEEP_CHECKS``, of which these are the ones that count.

    Returns:
        The records of those of the three that were asked for.
    """
    images = _split_images(root, splits)
    by_content: dict[str, list[tuple[str, str]]] = {}
    hashed: list[tuple[str, str, str, int]] = []
    unreadable = 0
    for split, relative, image in images:
        try:
            content = common.sha256_file(image)
        except OSError:
            unreadable += 1
            continue
        by_content.setdefault(content, []).append((split, relative))
        if "near_duplicates" in checks:
            value = _difference_hash(image)
            if value is None:
                unreadable += 1
            else:
                hashed.append((split, relative, content, value))
    left_out = f" {unreadable:,} image(s) could not be read and were left out." if unreadable else ""
    results = []
    if "split_leakage" in checks:
        leaking = [files for files in by_content.values() if len({split for split, _ in files}) > 1]
        results.append(_deep_result(
            "split_leakage", not leaking,
            f"No image appears in more than one split ({len(images):,} images compared).{left_out}" if not leaking
            else f"{len(leaking):,} image(s) appear in more than one split, so the evaluation sees what the model trained on.{left_out}",
            [" = ".join(path for _, path in files) for files in leaking], "The same content in more than one split.",
        ))
    if "repeated_images" in checks:
        repeated = []
        for files in by_content.values():
            for split in dict.fromkeys(split for split, _ in files):
                inside = [path for other, path in files if other == split]
                if len(inside) > 1:
                    repeated.append(inside)
        results.append(_deep_result(
            "repeated_images", not repeated,
            f"No image is repeated inside a split ({len(images):,} images compared).{left_out}" if not repeated
            else f"{len(repeated):,} image(s) appear more than once inside a split, which weighs them more in the training.{left_out}",
            [" = ".join(group) for group in repeated], "The same content more than once in a split.",
        ))
    if "near_duplicates" in checks:
        twins = _near_twins(hashed)
        results.append(_deep_result(
            "near_duplicates", not twins,
            f"No image has a look-alike in another split ({len(hashed):,} images compared).{left_out}" if not twins
            else f"{len(twins):,} of {len(hashed):,} images have a look-alike in another split (a burst of photos of the same animal "
                 f"shared out between the splits, for instance).{left_out}",
            [f"{path} ~ {twin} ({bits} bit{'' if bits == 1 else 's'} apart)" for path, (twin, bits) in sorted(twins.items())],
            "Looks like an image of another split, though it is not a copy of it.",
        ))
    return results


def dataset_statistics(directory: Path, config: YoloDataYaml) -> dict:
    """Images, labelled images and objects of each split, and objects of each class, for the README.

    Args:
        directory: The folder of the dataset.
        config: The config.

    Returns:
        ``split_stats``, ``class_stats`` and ``has_labels``; of what is on disk.
    """
    root = dataset_root(directory)
    split_stats = []
    class_counts = [0] * config.num_classes
    for split in [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]:
        images = _split_files(root / IMAGES_DIRNAME / split, suffixes=IMAGE_SUFFIXES)
        if not images:
            continue
        labels = _split_files(root / LABELS_DIRNAME / split, suffixes={".txt"})
        objects = 0
        for key in images.keys() & labels.keys():
            for line in labels[key].read_text(encoding="utf-8").splitlines():
                tokens = line.split()
                if tokens:
                    objects += 1
                    class_counts[int(tokens[0])] += 1
        split_stats.append({
            "split": split, "images": len(images),
            "labeled_images": len(images.keys() & labels.keys()), "objects": objects,
        })
    return {
        "split_stats": split_stats,
        "class_stats": [
            {"name": name, "objects": count, "percent": _percent(count, sum(class_counts))}
            for name, count in zip(config.names, class_counts)
        ],
        "has_labels": any(s["labeled_images"] for s in split_stats),
        "total_images": sum(s["images"] for s in split_stats),
        "total_objects": sum(class_counts),
    }


def _area(size: tuple[int, int]) -> int:
    """The pixels of an image of a size.

    Args:
        size: Width and height.

    Returns:
        Their product.

    Examples:
        >>> _area((640, 480))
        307200
    """
    return size[0] * size[1]


def _percent(part: int, whole: int) -> float:
    """A share as a percentage; 0 of nothing is 0.

    Args:
        part: The part.
        whole: The whole.

    Returns:
        The percentage.

    Examples:
        >>> _percent(1, 4), _percent(0, 0)
        (25.0, 0.0)
    """
    return 100 * part / whole if whole else 0.0


def full_statistics(directory: Path, config: YoloDataYaml) -> dict:
    """What the quality report tells of the data: totals, shares, objects per image, resolutions and duplicates.

    Every image is opened for its size and read for its hash, so it takes as long as reading the dataset once.

    Args:
        directory: The folder of the dataset.
        config: The config.

    Returns:
        ``total_images``, ``total_objects``, ``empty_images`` (a label file with no object), ``images_without_labels``,
        ``objects_per_image``, ``splits``, ``classes``, ``resolution`` (None without a readable image),
        ``unreadable_images`` and ``duplicates``.
    """
    root = dataset_root(directory)
    class_counts = [0] * config.num_classes
    splits: list[dict] = []
    sizes: list[tuple[int, int]] = []
    unreadable = empty = without_labels = total_objects = max_objects = 0
    seen: dict[str, list[tuple[str, str]]] = {}
    for split in [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]:
        images = _image_files(root / IMAGES_DIRNAME / split)
        if not images:
            continue
        labels = _split_files(root / LABELS_DIRNAME / split, suffixes={".txt"})
        split_objects = labeled = 0
        for key, image in images:
            relative = f"{IMAGES_DIRNAME}/{split}/{image.relative_to(root / IMAGES_DIRNAME / split).as_posix()}"
            objects = 0
            if key in labels:
                labeled += 1
                for line in labels[key].read_text(encoding="utf-8").splitlines():
                    tokens = line.split()
                    if tokens:
                        objects += 1
                        class_counts[int(tokens[0])] += 1
                empty += objects == 0
            else:
                without_labels += 1
            split_objects += objects
            max_objects = max(max_objects, objects)
            try:
                with Image.open(image) as picture:
                    sizes.append(picture.size)
            except (OSError, ValueError):
                unreadable += 1
            seen.setdefault(common.sha256_file(image), []).append((split, relative))
        total_objects += split_objects
        splits.append({"split": split, "images": len(images), "labeled_images": labeled, "objects": split_objects})
    total_images = sum(s["images"] for s in splits)
    for s in splits:
        s["percent_images"] = _percent(s["images"], total_images)
    smallest = min(sizes, key=_area) if sizes else (0, 0)
    largest = max(sizes, key=_area) if sizes else (0, 0)
    repeated = [files for files in seen.values() if len(files) > 1]
    across = [files for files in repeated if len({split for split, _ in files}) > 1]
    return {
        "total_images": total_images, "total_objects": total_objects, "empty_images": empty,
        "images_without_labels": without_labels,
        "objects_per_image": {"mean": total_objects / total_images if total_images else 0.0, "max": max_objects},
        "splits": splits,
        "classes": [
            {"name": name, "objects": count, "percent": _percent(count, total_objects)}
            for name, count in zip(config.names, class_counts)
        ],
        "resolution": {
            "min": list(smallest),
            "max": list(largest),
            "mean": [round(sum(size[0] for size in sizes) / len(sizes)), round(sum(size[1] for size in sizes) / len(sizes))],
        } if sizes else None,
        "unreadable_images": unreadable,
        "duplicates": {
            "groups": len(repeated), "across_splits": len(across),
            "examples": [[path for _, path in files] for files in (across or repeated)[:documentation.MAX_EXAMPLES]],
        },
    }


# Hugging Face Hub rejects a push with more than this many files in any one
# directory — see shard_large_splits. Same limit (and the same hash-bucket
# scheme, common._image_bucket) the Camtrap DP export already works around.
HFH_MAX_FILES_PER_DIRECTORY = 10_000


def _direct_files(directory: Path) -> list[Path]:
    """The files at the top of a folder.

    Args:
        directory: The folder.

    Returns:
        Them; none if there is no folder.
    """
    return [p for p in directory.iterdir() if p.is_file()] if directory.is_dir() else []


def shard_large_splits(output_dir: Path, *, max_files: int = HFH_MAX_FILES_PER_DIRECTORY) -> list[str]:
    """Spreads, for the Hub, a split with too many files in one folder over folders named by a hash.

    An image and its label go to the same one. It is still a valid YOLO dataset, and ``unshard_splits`` puts it back.

    Args:
        output_dir: The folder of the export.
        max_files: Most files of one folder.

    Returns:
        The splits spread.
    """
    sharded = []
    for split in [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]:
        split_dirs = [output_dir / IMAGES_DIRNAME / split, output_dir / LABELS_DIRNAME / split]
        files_by_dir = {d: _direct_files(d) for d in split_dirs}
        if all(len(files) <= max_files for files in files_by_dir.values()):
            continue
        for split_dir, files in files_by_dir.items():
            for file_path in files:
                bucket_dir = split_dir / image_bucket(file_path.stem)
                bucket_dir.mkdir(exist_ok=True)
                file_path.rename(bucket_dir / file_path.name)
        sharded.append(split)
    return sharded


def _is_shard_bucket(directory: Path) -> bool:
    """Whether a folder is one ``shard_large_splits`` made: named as a bucket, with only files of it.

    Args:
        directory: The folder.

    Returns:
        True when so.
    """
    files = _direct_files(directory)
    return (
        len(directory.name) == common.IMAGE_SHARD_HEX_CHARS and bool(files)
        and all(image_bucket(f.stem) == directory.name for f in files)
        and not any(p.is_dir() for p in directory.iterdir())
    )


def unshard_splits(directory: Path) -> None:
    """Undoes ``shard_large_splits``, in place.

    Args:
        directory: The folder of the dataset.
    """
    for dirname in (IMAGES_DIRNAME, LABELS_DIRNAME):
        for split in [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]:
            split_dir = directory / dirname / split
            if not split_dir.is_dir():
                continue
            for bucket_dir in [d for d in split_dir.iterdir() if d.is_dir() and _is_shard_bucket(d)]:
                for file_path in _direct_files(bucket_dir):
                    destination = split_dir / file_path.name
                    if not destination.exists():
                        file_path.rename(destination)
                if not any(bucket_dir.iterdir()):
                    bucket_dir.rmdir()


def sharded_splits(directory: Path) -> list[str]:
    """The splits whose images are spread over buckets.

    Args:
        directory: The folder of the dataset.

    Returns:
        Their names.
    """
    return [
        split for split in [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]
        if (directory / IMAGES_DIRNAME / split).is_dir()
        and any(d.is_dir() and _is_shard_bucket(d) for d in (directory / IMAGES_DIRNAME / split).iterdir())
    ]


def split_image_counts(directory: Path) -> dict[str, int]:
    """How many images each split has.

    Args:
        directory: The folder of the dataset.

    Returns:
        The number by split there is.
    """
    images_dir = dataset_root(directory) / IMAGES_DIRNAME
    return {
        split: len(_image_files(images_dir / split))
        for split in [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]
        if (images_dir / split).is_dir()
    }


def _coords_to_pixel_bbox(coords: list[float], width: int, height: int) -> list[float]:
    """A box or polygon of a label as a box in pixels, as the ImageFolder of Hugging Face takes it.

    Args:
        coords: Normalized: centre and size, or the points of a polygon.
        width: Of the image.
        height: Of the image.

    Returns:
        ``[x, y, width, height]``, from the top left corner.

    Examples:
        >>> _coords_to_pixel_bbox([0.5, 0.5, 0.5, 0.2], 100, 100)
        [25.0, 40.0, 50.0, 20.0]
    """
    if len(coords) == 4:
        cx, cy, w, h = coords
        box_w, box_h = w * width, h * height
        return [(cx * width) - box_w / 2, (cy * height) - box_h / 2, box_w, box_h]
    xs = [coords[i] * width for i in range(0, len(coords), 2)]
    ys = [coords[i] * height for i in range(1, len(coords), 2)]
    x_min, y_min = min(xs), min(ys)
    return [x_min, y_min, max(xs) - x_min, max(ys) - y_min]


def write_hf_metadata_jsonl(output_dir: Path) -> None:
    """Writes ``images/<split>/metadata.jsonl``, so that the viewer of the Hub draws the boxes.

    It only adds: training reads the labels as before. A metadata.jsonl of the dataset is kept as ``SOURCE_metadata.jsonl``. An image
    that cannot be read is listed without boxes. It is run after ``shard_large_splits``.

    Args:
        output_dir: The folder of the export.
    """
    root = dataset_root(output_dir)
    marker = output_dir / product.HUB_VIEWER_FILENAME
    # Of an earlier run over the same folder: those files are this app's, not the dataset's.
    written: list[str] = json.loads(marker.read_text(encoding="utf-8")) if marker.is_file() else []
    for split in [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]:
        images_split_dir = root / IMAGES_DIRNAME / split
        images = _image_files(images_split_dir)
        if not images:
            continue
        labels = _split_files(root / LABELS_DIRNAME / split, suffixes={".txt"})
        lines = []
        for key, image_path in images:
            entry: dict[str, Any] = {"file_name": image_path.relative_to(images_split_dir).as_posix()}
            label_path = labels.get(key)
            if label_path is not None:
                width: int | None
                height: int | None
                try:
                    with Image.open(image_path) as img:
                        width, height = img.size
                except Exception:
                    # Unreadable/corrupt image — skip its bounding boxes
                    # rather than fail the whole export over one bad file;
                    # it still gets a file_name row, just without "objects".
                    logger.warning(f"Could not read {image_path} to compute its bounding boxes for metadata.jsonl.")
                    width = height = None
                if width is not None and height is not None:
                    bboxes, categories = [], []
                    for line in label_path.read_text(encoding="utf-8").splitlines():
                        tokens = line.split()
                        if not tokens:
                            continue
                        categories.append(int(tokens[0]))
                        bboxes.append(_coords_to_pixel_bbox([float(t) for t in tokens[1:]], width, height))
                    if bboxes:
                        entry["objects"] = {"bbox": bboxes, "categories": categories}
            lines.append(json.dumps(entry))
        jsonl_path = images_split_dir / HF_METADATA_JSONL
        if jsonl_path.is_file() and split not in written:
            # The dataset's own — keep it rather than silently overwrite.
            jsonl_path.replace(images_split_dir / f"SOURCE_{HF_METADATA_JSONL}")
        # Its name is removed first: on a second run it is a link to the dataset's own file, which writing would change.
        jsonl_path.unlink(missing_ok=True)
        jsonl_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        if split not in written:
            written.append(split)
    if written:
        marker.write_text(json.dumps(written), encoding="utf-8")


def _remove_hub_viewer_files(export_dir: Path, target_dir: Path) -> None:
    """Takes out of what is handed on the files added for the viewer of the Hub, putting the dataset's own back.

    Args:
        export_dir: The export they were written in.
        target_dir: The copy being handed on.
    """
    marker = export_dir / product.HUB_VIEWER_FILENAME
    if not marker.is_file():
        return
    for split in json.loads(marker.read_text(encoding="utf-8")):
        split_dir = target_dir / IMAGES_DIRNAME / split
        (split_dir / HF_METADATA_JSONL).unlink(missing_ok=True)
        own = split_dir / f"SOURCE_{HF_METADATA_JSONL}"
        if own.is_file():
            own.replace(split_dir / HF_METADATA_JSONL)


# A self-contained record (Zenodo, B2SHARE) holds the whole dataset in a single zip: the repositories
# only host files, not folders. The images are already compressed, so the size of the files is the
# size of the zip.
ZIP_FILENAME = "yolo.zip"


class ZipPart(NamedTuple):
    """One archive of a self-contained export.

    Attributes:
        name: Its file name.
        contents: What is in it, for the README.
        files: Where each file is, and its path inside the zip.
        size: Bytes.
    """
    name: str  # "yolo.zip"
    contents: str  # what is in it, for the README
    files: list[tuple[Path, str]]  # (where the file is, its path inside the zip)
    size: int  # bytes


def _media_files(root: Path) -> list[Path]:
    """The images and labels of a dataset.

    Args:
        root: The root of the dataset.

    Returns:
        Them.
    """
    return [
        path
        for dirname in (IMAGES_DIRNAME, LABELS_DIRNAME)
        for split in [*REQUIRED_SPLITS, *OPTIONAL_SPLITS]
        if (root / dirname / split).is_dir()
        for path in sorted((root / dirname / split).rglob("*"))
        if path.is_file() and not _hidden_in(path, root)
    ]


def plan_zip_parts(root: Path) -> list[ZipPart]:
    """What goes in the zip of a self-contained export: data.yaml, images, labels and extras.

    The generated files and zips already there stay out. From an export that only points at the dataset, the images are zipped from
    where they are.

    Args:
        root: The root of the dataset.

    Returns:
        The one archive, as a list for the table of the README.
    """
    files = [
        (path, path.relative_to(root).as_posix()) for path in sorted(root.rglob("*"))
        if path.is_file() and not _hidden_in(path, root)
        and not (
            path.parent == root
            and (path.name in product.GENERATED_FILENAMES or path.name in product.BOOKKEEPING_FILENAMES or path.suffix == ".zip")
        )
    ]
    source = dataset_root(root)
    if source != root:
        files += [(path, path.relative_to(source).as_posix()) for path in _media_files(source)]
    contents = (
        f"`{DATA_YAML_FILENAME}`, `{IMAGES_DIRNAME}/`, `{LABELS_DIRNAME}/` and the extra files (`{ADDITIONAL_INFO_DIRNAME}/`)"
    )
    return [ZipPart(ZIP_FILENAME, contents, files, sum(path.stat().st_size for path, _ in files))]


def _human_size(size: int) -> str:
    """A size for a person.

    Args:
        size: Bytes.

    Returns:
        In B, KiB, MiB or GiB.

    Examples:
        >>> _human_size(512), _human_size(1536), _human_size(5 * 1024 ** 3)
        ('512 B', '1.5 KiB', '5.0 GiB')
    """
    value = float(size)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if value < 1024 or unit == "GiB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} B"


def _copy_source_pointer(source_dir: Path, target_dir: Path) -> None:
    """Hands on the pointer to where the images and labels are, if there is one.

    Args:
        source_dir: From.
        target_dir: To.
    """
    pointer = source_dir / SOURCE_POINTER_FILENAME
    if pointer.is_file():
        shutil.copy2(pointer, target_dir / SOURCE_POINTER_FILENAME)


def _acquisition_period(data: dict) -> Optional[dict]:
    """The period of the ``acquisition`` section, when it has both ends: where the images were taken, if ``collection_period`` is not given.

    Args:
        data: The content of data.yaml.

    Returns:
        ``start`` and ``end``, or None.

    Examples:
        >>> _acquisition_period({"acquisition": {"period": {"start": "2026-01-01", "end": "2026-01-31"}}})
        {'start': '2026-01-01', 'end': '2026-01-31'}
        >>> _acquisition_period({"acquisition": {"period": {"start": "2026-01-01"}}}) is None
        True
    """
    acquisition = documentation.parse(data).acquisition
    period = acquisition.period if acquisition else None
    return {"start": period.start, "end": period.end} if period and period.start and period.end else None


def _drop_local_path(data_yaml: Path) -> None:
    """Takes the ``path`` key out of a data.yaml to be published: it is a folder of the author's computer, and the splits of what
    is published are beside the file. The rest of the file stays as written.

    Args:
        data_yaml: The copy in the export.
    """
    text = data_yaml.read_text(encoding="utf-8")
    published = re.sub(r"""(?m)^(?:path|"path"|'path')[ \t]*:.*(\r?\n|$)""", "", text)
    if published != text:
        data_yaml.write_text(published, encoding="utf-8")


class YoloAdapter(ProductAdapter):
    """``ProductAdapter`` of a YOLO dataset, which is always published in mirror mode."""
    product_type = product.YOLO
    always_mirror = True  # see product.ProductAdapter.always_mirror

    def validate(self, input_dir: Path) -> None:
        """See ``ProductAdapter.validate``. The warnings go to the log."""
        for warning in check_dataset(input_dir):
            logger.warning(warning)

    def extract_metadata(self, input_dir: Path) -> dict:
        """See ``ProductAdapter.extract_metadata``.

        It raises for nothing that is missing, which is left None or empty for the user to fill in.
        """
        data = _load_data_yaml(input_dir)
        try:
            license_info = _resolve_license(data.get("license"))
        except RuntimeError:
            license_info = None
        try:
            authors = _resolve_authors(data.get("authors"))
        except RuntimeError:
            authors = []
        try:
            meta = YoloMetadata.model_validate(data)
        except ValidationError:
            meta = YoloMetadata()
        sections = self.documentation_sections(input_dir)
        return {
            "title": meta.title,
            "description": meta.description,
            "version": meta.version,
            "license": license_info,
            "authors": authors,
            "contact": [{"name": sections.contact.name}] if sections.contact and sections.contact.name else [],
            "language": sections.language,
            "grants": [g.model_dump(exclude_none=True) for g in sections.grants],
            "references": [p.model_dump(exclude_none=True) for p in sections.related_publications],
            "homepage": meta.homepage,
            "keywords": meta.keywords,
            "publisher": _resolve_publisher(data.get("publisher")),
            "copyright_holders": _resolve_copyright_holders(data.get("copyright_holders")),
            "collection_period": product.resolve_collection_period(data.get("collection_period") or _acquisition_period(data)),
        }

    def checkout_release(self, input_dir: Path, *, version: Optional[str]) -> Optional[str]:
        """See ``ProductAdapter.checkout_release``."""
        return None  # a YOLO dataset's raw source isn't a git checkout in this pipeline's sense

    def prepare(
        self, input_dir: Path, output_dir: Path, *, mirror: bool, image_timeout: int,
        media_dir: Optional[Path] = None, media_cache_dir: Optional[Path] = None,
        media_in_place: bool = False,
    ) -> None:
        # media_in_place: output_dir gets no images/labels — just data.yaml, the extras and a pointer
        # to where they are (see SOURCE_POINTER_FILENAME): a build that ends in a zip packs them
        # straight from there (see plan_zip_parts), with no copy or link of each one first.
        # image_timeout, media_dir and media_cache_dir are accepted for
        # interface parity with CamtrapDPAdapter but unused: the images are
        # already local files — alongside input_dir itself, or wherever its
        # working-copy pointer says (see dataset_root) — with nothing to
        # download. mirror is ignored too (see always_mirror): there's no
        # external host a Link-mode export could point YOLO images at, so
        # the images/ (and labels/, if present) tree is always copied.
        """See ``ProductAdapter.prepare``.

        ``mirror``, ``image_timeout``, ``media_dir`` and ``media_cache_dir`` are not used: the images are local files, always copied.
        With ``media_in_place``, only data.yaml, the extras and a pointer to the dataset are put in the export, which a build that ends
        in a zip reads the images from.
        """
        shutil.copy2(_data_yaml_path(input_dir), _data_yaml_path(output_dir))
        _drop_local_path(_data_yaml_path(output_dir))
        root = dataset_root(input_dir)
        remove_gps = removes_gps(input_dir)
        # An image that has to be cleaned cannot be zipped from where it is.
        if media_in_place and not remove_gps:
            pointer = YoloSourcePointer(root=root.resolve())
            (output_dir / SOURCE_POINTER_FILENAME).write_text(pointer.model_dump_json(), encoding="utf-8")
        else:
            _copy_splits(root, output_dir, IMAGES_DIRNAME)
            _copy_splits(root, output_dir, LABELS_DIRNAME)
        copy_extra_files(root, output_dir, own_metadata_json=root.resolve() == input_dir.resolve())
        if remove_gps:
            remove_gps_from_copies(output_dir)
        self.validate(output_dir)

    def anonymize_coordinates(self, input_dir: Path, *, decimals: int) -> None:
        """See ``ProductAdapter.anonymize_coordinates``."""
        pass  # a YOLO dataset has no GPS coordinates of its own

    def randomize_media_ids(self, input_dir: Path, *, domain: str = "localhost") -> None:
        """See ``ProductAdapter.randomize_media_ids``."""
        pass  # a YOLO dataset has no mediaID of its own

    def extract_core_files(self, output_dir: Path, target_dir: Path) -> None:
        """See ``ProductAdapter.extract_core_files``.

        The splits spread for the Hub are put back. An export built in place hands on its pointer; a self-contained one is taken out of
        its zip.
        """
        target_dir.mkdir(parents=True, exist_ok=True)
        data_yaml_source = _data_yaml_path(output_dir)
        if data_yaml_source.is_file():
            shutil.copy2(data_yaml_source, _data_yaml_path(target_dir))
            _copy_splits(output_dir, target_dir, IMAGES_DIRNAME)
            _copy_splits(output_dir, target_dir, LABELS_DIRNAME)
            for entry in output_dir.iterdir():
                # additional_info/ travels on;
                # this repo's own generated files, record and zip don't.
                own = product.GENERATED_FILENAMES | product.RECORD_FILENAMES
                if _is_extra_entry(entry) and entry.name not in own and entry.suffix != ".zip":
                    if entry.is_dir():
                        shutil.copytree(entry, target_dir / entry.name, dirs_exist_ok=True)
                    else:
                        shutil.copy2(entry, target_dir / entry.name)
            # A Hugging Face Hub build/download may be sharded (see
            # shard_large_splits) — hand everything downstream (the next
            # repo in the chain, the user's own output_dir) the original
            # layout instead.
            unshard_splits(target_dir)
            _remove_hub_viewer_files(output_dir, target_dir)
            _copy_source_pointer(output_dir, target_dir)
            return

        if (output_dir / SOURCE_POINTER_FILENAME).is_file():
            # Built in place (see prepare): the images and labels were never copied, they are
            # still where the pointer says — hand on just the small files, out of the zip.
            for zip_path in sorted(output_dir.glob("*.zip")):
                with zipfile.ZipFile(zip_path) as zf:
                    for name in zf.namelist():
                        if name == DATA_YAML_FILENAME or name.startswith(f"{ADDITIONAL_INFO_DIRNAME}/"):
                            if not name.endswith("/"):
                                destination = member_path(target_dir, name)
                                destination.parent.mkdir(parents=True, exist_ok=True)
                                destination.write_bytes(zf.read(name))
            _copy_source_pointer(output_dir, target_dir)
            return

        # --self-contained mode already bundled data.yaml/images/labels into a
        # zip and removed the loose copies (see bundle_local_zip/
        # common.cleanup_self_contained_sources) — pull them back out of that
        # zip instead, so this repo's own "prepared" output
        # (output_mode='prepared') and whatever repo comes next in the
        # publish order (see PublishingService's chaining) still
        # get something usable.
        for zip_path in sorted(output_dir.glob("*.zip")):
            with zipfile.ZipFile(zip_path) as zf:
                for name in zf.namelist():
                    if name.endswith("/"):
                        continue
                    destination = member_path(target_dir, name)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(zf.read(name))

    def link_media_to_hfh(self, output_dir: Path, hfh_repo_id: str) -> int:
        """See ``ProductAdapter.link_media_to_hfh``."""
        return 0  # nothing to rewrite — images/ has no remote-URL references

    def bundle_local_zip(self, input_dir: Path, output_dir: Path, zip_path: Path, *, embed_images: bool) -> None:
        # embed_images is always true in practice here: the images/ tree IS
        # the dataset, there's no "loose alongside the zip" mode like
        # Camtrap DP's camtrapdp-local.zip.
        """See ``ProductAdapter.bundle_local_zip``."""
        for part in plan_zip_parts(output_dir):
            with zipfile.ZipFile(zip_path, "w") as zf:
                for file_path, arcname in part.files:
                    zf.write(file_path, arcname)

    def record_summary(self, output_dir: Path) -> str:
        """See ``ProductAdapter.record_summary``: the classes, what the zip holds, the documents and how to cite, as HTML.

        It reads what ``write_documentation`` left (dataset_metadata.json) and the zip, so it is told only of a record that was prepared.
        """
        try:
            classes = json.loads((output_dir / documentation.DATASET_METADATA_FILENAME).read_text(encoding="utf-8")).get("classes") or []
        except (OSError, ValueError):
            classes = []
        parts = []
        if classes:
            shown = "".join(f"<li>{i}: {html.escape(str(name))}</li>" for i, name in enumerate(classes[:SUMMARY_MAX_CLASSES]))
            more = f"<li>and {len(classes) - SUMMARY_MAX_CLASSES} more</li>" if len(classes) > SUMMARY_MAX_CLASSES else ""
            parts.append(f"<h3>Classes ({len(classes)})</h3><ul>{shown}{more}</ul>")
        for zip_path in sorted(output_dir.glob("*.zip")):
            with zipfile.ZipFile(zip_path) as zf:
                top = sorted({name.split("/")[0] for name in zf.namelist() if name})
            what = {
                DATA_YAML_FILENAME: "the YOLO configuration (splits, classes)",
                IMAGES_DIRNAME: "the images, by split", LABELS_DIRNAME: "one label file per image",
                ADDITIONAL_INFO_DIRNAME: "the files that came with the dataset",
            }
            items = "".join(
                f"<li><code>{html.escape(name)}</code>{': ' + what[name] if name in what else ''}</li>" for name in top
            )
            parts.append(f"<h3>Contents of {html.escape(zip_path.name)}</h3><ul>{items}</ul>")
        documents = [n for n in sorted(documentation.DOCUMENTATION_FILENAMES) if (output_dir / n).is_file()]
        if documents:
            parts.append(
                "<h3>Documentation</h3><p>Beside the README: "
                + ", ".join(f"<code>{html.escape(n)}</code>" for n in documents) + ".</p>"
            )
        parts.append(
            "<h3>How to cite</h3><p>Cite this dataset with its DOI (see &ldquo;Cite as&rdquo; on this page); "
            "the record also has a <code>CITATION.cff</code> file.</p>"
        )
        return "".join(parts)

    def completeness_data(self, input_dir: Path) -> dict:
        """See ``ProductAdapter.completeness_data``: what the metadata says and the documentation sections of data.yaml."""
        sections = self.documentation_sections(input_dir).model_dump(exclude_none=True)
        return {**self.extract_metadata(input_dir), **{k: v for k, v in sections.items() if v not in ("", [], {})}}

    def documentation_sections(self, directory: Path) -> documentation.Documentation:
        """The optional documentation sections of a dataset's data.yaml; one that is not valid is left out.

        Args:
            directory: The folder of the dataset.

        Returns:
            The sections.
        """
        try:
            return documentation.parse(_load_data_yaml(directory))
        except RuntimeError:
            return documentation.Documentation()

    def write_documentation(self, output_dir: Path, folder: str = "") -> list[str]:
        """See ``ProductAdapter.write_documentation``.

        A document the dataset brings in ``documentation/`` is used as it is; the others are written from the sections of data.yaml
        and from the data. The report of the checks does not stop the publication: a check that cannot run says so in it.
        """
        sections = self.documentation_sections(output_dir)
        config = parse_data_yaml(output_dir)
        metadata = self.extract_metadata(output_dir)
        title = metadata.get("title") or "the dataset"
        stats = full_statistics(output_dir, config)
        try:
            checks = structure_checks(output_dir)
        except Exception as exc:  # noqa: BLE001 — a check that breaks is a line of the report, not a failed publication
            checks = [{"label": "Structure checks", "ok": False, "message": f"could not run: {exc}"}]
        splits = [s["split"] for s in stats["splits"]]
        class_stats = [{"name": c["name"], "objects": c["objects"]} for c in stats["classes"]]
        texts = {
            documentation.METHODOLOGY_FILENAME: documentation.render_methodology(title, sections),
            documentation.ANNOTATION_GUIDELINES_FILENAME: documentation.render_annotation_guidelines(title, sections),
            documentation.DATA_DICTIONARY_FILENAME: documentation.render_data_dictionary(title, class_stats, stats["splits"], splits, zipped=not folder),
            documentation.QUALITY_REPORT_FILENAME: documentation.render_quality_report(title, stats, checks),
            documentation.DATASET_METADATA_FILENAME: documentation.build_dataset_metadata(
                metadata, sections, stats, [c["name"] for c in stats["classes"]],
            ),
        }
        own = dataset_root(output_dir) / documentation.OWN_DOCUMENTATION_DIRNAME
        target = output_dir / folder if folder else output_dir
        target.mkdir(parents=True, exist_ok=True)
        written = []
        for name in self._documentation_names(output_dir, sections):
            brought = own / name
            if brought.is_file() and name.endswith(".md"):
                (target / name).write_bytes(brought.read_bytes())
            else:
                (target / name).write_text(texts[name] or "", encoding="utf-8")
            written.append(name)
        return written

    def _documentation_names(self, directory: Path, sections: documentation.Documentation) -> list[str]:
        """The documents of a record: those its sections call for, and those the dataset brings in ``documentation/``.

        Args:
            directory: The folder of the dataset.
            sections: Its sections.

        Returns:
            The names, in the order of the README.
        """
        names = documentation.filenames(sections)
        own = dataset_root(directory) / documentation.OWN_DOCUMENTATION_DIRNAME
        brought = [
            name for name in sorted(documentation.DOCUMENTATION_FILENAMES)
            if name.endswith(".md") and name not in names and (own / name).is_file()
        ]
        return [*names[:-3], *brought, *names[-3:]] if brought else names

    def readme_context(self, output_dir: Path) -> dict:
        """See ``ProductAdapter.readme_context``."""
        config = parse_data_yaml(output_dir)  # names already normalized to a list
        try:
            homepage = YoloMetadata.model_validate(_load_data_yaml(output_dir)).homepage
        except ValidationError:
            homepage = None
        stats = dataset_statistics(output_dir, config)
        sections = self.documentation_sections(output_dir)
        total_images = sum(s["images"] for s in stats["split_stats"])
        return {
            "num_classes": config.num_classes, "class_names": config.names,
            **stats,
            "sharded_splits": sharded_splits(output_dir),
            # The zip archive a self-contained record (Zenodo, B2SHARE) is made of — see plan_zip_parts.
            "zip_parts": [
                {"name": part.name, "contents": part.contents, "size": _human_size(part.size)}
                for part in plan_zip_parts(output_dir)
            ],
            # The dataset's own homepage, if data.yaml gives one — where the
            # README's "Contributing" section points (omitted otherwise).
            "contributing_url": homepage,
            # Extra text for the shared README "Funding" section (see
            # templates/common/_readme-funding.md.j2), from data.yaml's own
            # "funding" key — the wizard's metadata editor writes it there.
            "funding_extra": (_read_funding(output_dir) or "").strip(),
            # Same for the README's "Acknowledgements" section (see
            # templates/common/_readme-acknowledgements.md.j2).
            "acknowledgements_extra": (_read_text_key(output_dir, "acknowledgements") or "").strip(),
            # Hugging Face Hub Dataset Card discovery fields (see
            # README-yolo-body.md.j2's frontmatter) — size_category is
            # computed from what's actually on disk (common.hf_size_category),
            # never hand-maintained, so it can't go stale.
            "task_categories": ["object-detection"],
            "tags": [*_BASE_TAGS, *(k for k in (_read_text_key(output_dir, "keywords") or []) if k not in _BASE_TAGS)],
            "size_category": common.hf_size_category(total_images),
            # What the documentation sections of data.yaml add (see yolo_documentation): the README tells where to find them.
            "documentation_files": self._documentation_names(output_dir, sections),
            "grants": [grant.model_dump() for grant in sections.grants],
            "acknowledged_work": documentation.acknowledged_work(sections),
            # What data.yaml says about when the dataset should not be used (its "limitations" key): the README shows it first.
            "limitations": (sections.limitations or "").strip(),
            "usage": sections.usage.model_dump() if sections.usage and documentation.has_content(sections.usage.model_dump()) else None,
        }


class YoloEditableMetadata(BaseModel):
    """This tool's own metadata keys in data.yaml (not part of the YOLO
    spec) — what the web wizard's metadata editor reads and writes back
    (see read_editable_fields/update_editable_fields). An empty value
    removes the key from data.yaml."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: Optional[str] = None
    description: Optional[str] = None
    version: Optional[str] = None
    homepage: Optional[str] = None
    keywords: Annotated[list[str], BeforeValidator(normalize_keywords)] = Field(default_factory=list)
    # Free text (Markdown) appended to the README's "Funding" section, after
    # the standard WildINTEL text — see readme_context's funding_extra.
    funding: Optional[str] = None
    # Same, for the "Acknowledgements" section — see readme_context's
    # acknowledgements_extra.
    acknowledgements: Optional[str] = None
    license: Optional[YoloLicense] = None
    authors: list[YoloAuthor] = Field(default_factory=list)
    # Same meaning as metadata.json's own publisher/copyright_holders —
    # picked in the wizard from settings.toml's PRODUCT.organizations.
    publisher: Optional[YoloPublisher] = None
    copyright_holders: list[NonBlankText] = Field(default_factory=list)
    # The optional documentation sections (see yolo_documentation): the record's documents are written from them.
    acquisition: Optional[documentation.Acquisition] = None
    annotation: Optional[documentation.Annotation] = None
    inclusion_criteria: Optional[str] = None
    preprocessing: Optional[str] = None
    limitations: Optional[str] = None
    intended_use: Optional[str] = None
    personal_data: Optional[str] = None
    known_biases: Optional[str] = None
    split_method: Optional[str] = None
    usage: Optional[documentation.Usage] = None
    related_publications: list[documentation.Publication] = Field(default_factory=list)
    contact: Optional[documentation.Contact] = None
    language: Optional[str] = None
    grants: list[documentation.Grant] = Field(default_factory=list)


def _pruned(value: Any) -> Any:
    """A value without what says nothing: a blank text, an empty list or mapping, None.

    Args:
        value: Text, list, mapping or scalar.

    Returns:
        The value with the empty parts out; None if nothing is left.

    Examples:
        >>> _pruned({"a": None, "b": {"c": ""}, "d": ["x", " "], "e": 0})
        {'d': ['x'], 'e': 0}
        >>> _pruned({"a": []}) is None
        True
    """
    if isinstance(value, dict):
        kept = {k: v for k, v in ((k, _pruned(v)) for k, v in value.items()) if v is not None}
        return kept or None
    if isinstance(value, list):
        kept_list = [v for v in (_pruned(v) for v in value) if v is not None]
        return kept_list or None
    if isinstance(value, str):
        return value.strip() or None
    return value


def _read_text_key(directory: Path, key: str) -> Optional[str]:
    """A text key of data.yaml.

    Args:
        directory: The folder of the dataset.
        key: The key.

    Returns:
        It, or None.
    """
    try:
        return getattr(YoloMetadata.model_validate(_load_data_yaml(directory)), key)
    except (ValidationError, RuntimeError):
        return None


def _read_funding(directory: Path) -> Optional[str]:
    """The ``funding`` of data.yaml.

    Args:
        directory: The folder of the dataset.

    Returns:
        It, or None.
    """
    return _read_text_key(directory, "funding")


def removes_gps(directory: Path) -> bool:
    """Whether the GPS position is to be removed from the published images: ``remove_gps: true`` in data.yaml.

    Args:
        directory: The folder of the dataset.

    Returns:
        True when so.
    """
    return _load_data_yaml(directory).get(REMOVE_GPS_KEY) is True


def set_remove_gps(directory: Path, remove: bool) -> None:
    """Writes or takes out ``remove_gps`` in data.yaml, meant for a working copy.

    Args:
        directory: The folder of the dataset.
        remove: Whether the position is removed from the published images.
    """
    data = _load_data_yaml(directory)
    if remove:
        data[REMOVE_GPS_KEY] = True
    else:
        data.pop(REMOVE_GPS_KEY, None)
    _data_yaml_path(directory).write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")


def remove_gps_from_image(path: Path, name: str = "") -> None:
    """Removes the GPS position from one image to be published, without writing over a file it may be linked to.

    Args:
        path: The image.
        name: What to call it in an error; its file name if empty.

    Raises:
        InvalidProduct: it cannot be read, or its position cannot be removed: publishing it could give it away.
    """
    name = name or path.name
    found = _has_gps(path)
    if found is False:
        return
    if found is None:
        raise InvalidProduct(f"{name} cannot be read, so it is not known whether it has a GPS position to remove.")
    clean = path.with_name(f".{path.name}.without-gps")
    shutil.copy2(path, clean)
    strip_gps(clean)
    if _has_gps(clean) is not False:
        clean.unlink()
        raise InvalidProduct(f"The GPS position of {name} cannot be removed: take it out of the file, or leave the image out.")
    os.replace(clean, path)


def remove_gps_from_copies(export_dir: Path) -> None:
    """Removes the GPS position from every image of an export.

    An image of an export may be a link to the user's own file, so it is never written over: a copy of it is cleaned and takes its
    name.

    Args:
        export_dir: The folder of the export.

    Raises:
        InvalidProduct: an image cannot be read, or its position cannot be removed: publishing it could give it away.
    """
    for path in sorted(export_dir.rglob("*")):
        if path.suffix.lower() not in IMAGE_SUFFIXES or not path.is_file() or _hidden_in(path, export_dir):
            continue
        remove_gps_from_image(path, path.relative_to(export_dir).as_posix())


def read_editable_fields(directory: Path) -> dict:
    """The editable keys of data.yaml; a missing or malformed one is empty.

    Args:
        directory: The folder of the dataset.

    Returns:
        The values.
    """
    fields = YoloAdapter().extract_metadata(directory)
    # funding/acknowledgements only feed the README (see readme_context), so
    # they never go through extract_metadata/metadata.json — read straight
    # from data.yaml.
    return {
        **fields, "funding": _read_funding(directory),
        "acknowledgements": _read_text_key(directory, "acknowledgements"),
        **YoloAdapter().documentation_sections(directory).model_dump(),
    }


def update_editable_fields(directory: Path, fields: YoloEditableMetadata | dict) -> None:
    """Writes the editable keys in data.yaml, leaving the rest; YAML comments are lost, so it is meant for a working copy.

    Args:
        directory: The folder of the dataset.
        fields: The values; an empty one removes its key.

    Raises:
        ValueError: a value is not valid.
    """
    if isinstance(fields, dict):
        fields = YoloEditableMetadata.model_validate(fields)
    data = _load_data_yaml(directory)
    for key, value in fields.model_dump().items():
        if key in ("license", "publisher") and value:
            value = {k: v for k, v in value.items() if v}
        elif key == "authors":
            value = [{k: v for k, v in author.items() if v} for author in value]
        elif key in documentation.Documentation.model_fields:
            value = _pruned(value)
        if value:
            data[key] = value
        else:
            data.pop(key, None)
    _data_yaml_path(directory).write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8",
    )
