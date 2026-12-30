"""Generic "what am I publishing" abstraction so hfh/zenodo/b2share don't
need to know the shape of the underlying product (a Camtrap DP package, a
YOLO dataset, ...). Each product type gets its own ProductAdapter (see
camtrapdp_adapter.py, yolo_adapter.py) that knows how to validate/extract
metadata/copy its own files; the repo services only ever deal with the
generic metadata.json envelope this module reads/writes.

Pipeline shape:
  1. Once the raw product is obtained (Trapper download, a local directory
     picked by the user...), generate_metadata_json() is called ONCE: it
     validates the product and best-effort extracts its generic metadata
     (title, description, version, license, authors, homepage), writing
     metadata.json alongside the raw product files.
  2. If missing_required_fields() on the result is non-empty, the product
     itself didn't provide everything we need — the UI collects the rest
     from the user and calls update_metadata_json() to fill the gaps before
     moving on.
  3. From then on, every publish step's input_dir carries both the raw
     product AND metadata.json. Each repo's prepare_*_export reads
     metadata.json (via read_metadata_json) to learn the product_type (and
     look up the right adapter) and the already-extracted fields — it never
     re-derives them from the underlying format.
  4. Once a repo finishes publishing, it calls append_publish_history() on
     the metadata.json it carried into its own output_dir, recording what it
     did — that's the flow's accumulating history, travelling forward to
     whichever repo publishes next.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import AbstractSet, Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator

from wildintel_publisher.modules.products.infrastructure.card_yaml import spdx_identifier
from wildintel_publisher.modules.products.domain.envelope import (  # noqa: F401
    AI_MODEL,
    IMAGE_GALLERY,
    BOOKKEEPING_FILENAMES, HUB_VIEWER_FILENAME, RECORD_FILENAMES,
    CAMTRAPDP,
    GENERATED_FILENAMES,
    METADATA_FILENAME,
    REQUIRED_METADATA_FIELDS,
    SOFTWARE,
    SOURCE_POINTER_FILENAME,
    YOLO,
    missing_required_fields,
)
from wildintel_publisher.shared.keywords import normalize_keywords
from wildintel_publisher.shared.orcid import normalize_orcid
from wildintel_publisher.shared.ror import normalize_ror
from wildintel_publisher.modules.products.domain.ports import ProductAdapter
from wildintel_publisher.shared.errors import InvalidProduct, InvalidRequest, NotPrepared


class ProductLicense(BaseModel):
    """The ``license`` of metadata.json."""

    model_config = ConfigDict(extra="forbid")

    id: str | None = None
    name: str | None = None
    url: str | None = None


class ProductAuthor(BaseModel):
    """One entry of ``authors`` of metadata.json."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    # A person's names apart (both or none, and ``name`` is then both together): the records and CITATION.cff tell them apart.
    given_names: str | None = None
    family_names: str | None = None
    affiliation: str | None = None
    # The ORCID iD, such as 0000-0002-1825-0097; CITATION.cff and Zenodo get it.
    orcid: str | None = None
    # The ROR identifier of the organization of the affiliation, such as 03yxnpp24: the README and the documents get it. Zenodo's
    # deposit API has no field for it in the creators.
    ror: str | None = None

    @model_validator(mode="after")
    def _names_apart(self) -> "ProductAuthor":
        """The names apart count only when both are there, and give the ``name`` if it is missing.

        Returns:
            The author.

        Examples:
            >>> ProductAuthor(given_names="Ana María", family_names="López").name
            'Ana María López'
            >>> ProductAuthor(name="Ana López", given_names="Ana").given_names is None
            True
        """
        given = (self.given_names or "").strip()
        family = (self.family_names or "").strip()
        if given and family:
            self.given_names, self.family_names = given, family
        else:
            # Only what was written is touched: a key that was not given stays unset, and is not in what the API answers.
            if self.given_names is not None:
                self.given_names = None
            if self.family_names is not None:
                self.family_names = None
        if not (self.name or "").strip() and self.given_names:
            self.name = f"{self.given_names} {self.family_names}"
        return self

    @field_validator("orcid")
    @classmethod
    def _an_orcid_id(cls, value: str | None) -> str | None:
        """Checks the ORCID iD and keeps it without the address of orcid.org.

        Args:
            value: What was written.

        Returns:
            The iD, or None if blank.

        Raises:
            ValueError: it is not an ORCID iD.
        """
        return normalize_orcid(value) if value and value.strip() else None

    @field_validator("ror")
    @classmethod
    def _a_ror_id(cls, value: str | None) -> str | None:
        """Checks the ROR identifier and keeps it without the address of ror.org.

        Args:
            value: What was written.

        Returns:
            The identifier, or None if blank.

        Raises:
            ValueError: it is not a ROR identifier.
        """
        return normalize_ror(value) if value and value.strip() else None


class ProductGrant(BaseModel):
    """A grant of the funding of a record: Zenodo links the record to it by the DOI of the funder and the code of the grant."""

    model_config = ConfigDict(extra="forbid")

    funder_doi: str
    code: str
    funder: str | None = None
    title: str | None = None


class ProductReference(BaseModel):
    """A publication related to a record: its citation and, if it has one, its DOI."""

    model_config = ConfigDict(extra="forbid")

    citation: str
    doi: str | None = None


# The roles of a contributor and the relations and kinds of a related work are those of the DataCite Metadata Schema, which
# Zenodo takes as they are.
CONTRIBUTOR_TYPES = (
    "ContactPerson", "DataCollector", "DataCurator", "DataManager", "Distributor", "Editor", "HostingInstitution", "Producer",
    "ProjectLeader", "ProjectManager", "ProjectMember", "RegistrationAgency", "RegistrationAuthority", "RelatedPerson",
    "Researcher", "ResearchGroup", "RightsHolder", "Sponsor", "Supervisor", "WorkPackageLeader", "Other",
)
RELATION_TYPES = (
    "isCitedBy", "cites", "isSupplementTo", "isSupplementedBy", "isContinuedBy", "continues", "isDescribedBy", "describes",
    "hasVersion", "isVersionOf", "isNewVersionOf", "isPreviousVersionOf", "isPartOf", "hasPart", "isReferencedBy", "references",
    "isDocumentedBy", "documents", "isCompiledBy", "compiles", "isVariantFormOf", "isOriginalFormOf", "isIdenticalTo",
    "isAlternateIdentifier", "isReviewedBy", "reviews", "isDerivedFrom", "isSourceOf", "requires", "isRequiredBy",
    "isObsoletedBy", "obsoletes",
)
RESOURCE_TYPES = (
    "publication", "dataset", "software", "model", "image", "video", "poster", "presentation", "lesson", "physicalobject", "other",
)


class ProductContributor(BaseModel):
    """Someone who took part, with the DataCite role Zenodo shows: a project leader, a rights holder, a contact person…"""

    model_config = ConfigDict(extra="forbid")

    name: str
    type: Literal[CONTRIBUTOR_TYPES] = "Other"  # type: ignore[valid-type]
    affiliation: str | None = None
    orcid: str | None = None


class ProductRelatedWork(BaseModel):
    """Another work of the ecosystem a record is related to: a dataset or a model it handles, its paper, its documentation."""

    model_config = ConfigDict(extra="forbid")

    identifier: str
    relation: Literal[RELATION_TYPES]  # type: ignore[valid-type]
    resource_type: Literal[RESOURCE_TYPES] = "other"  # type: ignore[valid-type]


class ProductPublisher(BaseModel):
    """The ``publisher`` of metadata.json, written in the ``preferred-citation`` of CITATION.cff."""

    model_config = ConfigDict(extra="forbid")

    name: str
    website: str | None = None
    email: str | None = None


class ProductPeriod(BaseModel):
    """The first and last day the data were collected, ISO dates. Zenodo gets it as a date "Collected"."""

    model_config = ConfigDict(extra="forbid")

    start: date
    end: date

    @model_validator(mode="after")
    def _end_not_before_start(self) -> "ProductPeriod":
        """Checks the order of the dates.

        Returns:
            The period.

        Raises:
            ValueError: it ends before it starts.
        """
        if self.end < self.start:
            raise ValueError(f"end ({self.end}) is before start ({self.start})")
        return self


def resolve_collection_period(value: Any) -> Optional[dict]:
    """Reads a period of collection; best effort, as a bad optional key is skipped.

    Args:
        value: ``{"start", "end"}``.

    Returns:
        The two dates as ``YYYY-MM-DD``, or None if missing or not valid.

    Examples:
        >>> resolve_collection_period({"start": "2026-01-01", "end": "2026-02-01"})
        {'start': '2026-01-01', 'end': '2026-02-01'}
        >>> resolve_collection_period({"start": "2026-02-01", "end": "2026-01-01"}) is None
        True
    """
    try:
        return ProductPeriod.model_validate(value).model_dump(mode="json")
    except ValidationError:
        return None


class ProductMetadata(BaseModel):
    """The schema of metadata.json, which every adapter fills and every repository reads.

    It says the shape only: whether a field must be there for a type is the rule of its adapter. ``contact``, ``publisher``,
    ``copyright_holders`` and ``collection_period`` are apart from ``authors`` because CITATION.cff or the repositories have places of
    their own for them.
    """

    model_config = ConfigDict(extra="forbid")

    product_type: str
    title: str | None = None
    description: str | None = None
    version: str | None = None
    license: ProductLicense | None = None
    authors: list[ProductAuthor] = Field(default_factory=list)
    # Contributors with role "contact" (Camtrap DP only — see
    # common.resolve_contact) — CITATION.cff's own top-level "contact"
    # field is exactly for these, so they're kept separate from "authors"
    # rather than credited as authors too.
    contact: list[ProductAuthor] = Field(default_factory=list)
    # Contributor with role "publisher" (Camtrap DP only — see
    # common.resolve_publisher) — CITATION.cff has no top-level "publisher"
    # field (only inside a "reference" object), so write_citation renders
    # this inside a preferred-citation block instead.
    publisher: ProductPublisher | None = None
    # Names of contributors with role "rightsHolder" (Camtrap DP only —
    # see common.resolve_copyright_holders) — same reasoning as publisher
    # above, rendered as preferred-citation.copyright's free-text string.
    copyright_holders: list[str] = Field(default_factory=list)
    # First/last day the data was collected (Camtrap DP only: datapackage.json's
    # `temporal`; YOLO: data.yaml's `collection_period`) — optional. Zenodo
    # shows it under "Dates" as "Collected".
    collection_period: ProductPeriod | None = None
    homepage: str | None = None
    # Words that describe it (AI Dataset: data.yaml's `keywords`; AI model: model.yaml's): the keywords of the Zenodo record, of
    # CITATION.cff and the tags of the Hugging Face card.
    keywords: list[str] = Field(default_factory=list)
    # The language of the documentation and the data, three letters ISO 639-3 (AI Dataset: data.yaml's `language`).
    language: str | None = None
    # The grants that funded it and the publications related to it (AI Dataset: data.yaml's `grants` and `related_publications`).
    grants: list[ProductGrant] = Field(default_factory=list)
    references: list[ProductReference] = Field(default_factory=list)
    # AI model only, from model.yaml: a DOI or address of what it was trained with, and the address of its code.
    training_dataset: str | None = None
    code_url: str | None = None
    # Software only (from CITATION.cff, software.yaml and codemeta.json): who else took part and with what role, the works it is related
    # to, and the technical data that Zenodo has no field for, which goes to codemeta.json.
    contributors: list[ProductContributor] = Field(default_factory=list)
    related_works: list[ProductRelatedWork] = Field(default_factory=list)
    repository_code: str | None = None
    # The git tag the published code is at, if the version has one.
    release_tag: str | None = None
    # True when the code is a snapshot with no git history (a folder or a zip): it has no tag, and its version is that of CITATION.cff.
    source_snapshot: bool = False
    documentation_url: str | None = None
    issue_tracker: str | None = None
    development_status: str | None = None
    programming_languages: list[str] = Field(default_factory=list)
    operating_systems: list[str] = Field(default_factory=list)
    requirements: list[str] = Field(default_factory=list)
    runtime_platform: list[str] = Field(default_factory=list)
    application_category: str | None = None
    release_notes: str | None = None
    build_instructions: str | None = None
    continuous_integration: str | None = None
    # Said in software.yaml and written to the README of the record: how to install and use it, contribute, and the hardware it needs.
    installation: str | None = None
    usage: str | None = None
    contributing: str | None = None
    hardware: list[str] = Field(default_factory=list)
    publish_history: list[dict[str, Any]] = Field(default_factory=list)

    @model_validator(mode="after")
    def _a_license_identifier(self) -> "ProductMetadata":
        """The license of a dataset or of software is an identifier, as that of a model is: see ``spdx_identifier``."""
        if self.product_type in (YOLO, SOFTWARE) and self.license:
            spdx_identifier(self.license.id or self.license.name)  # the name stands for the id when there is none
        return self


_ADAPTERS: dict[str, ProductAdapter] = {}


def register_adapter(adapter: ProductAdapter) -> None:
    """Makes a type of product known.

    Args:
        adapter: Its adapter.
    """
    _ADAPTERS[adapter.product_type] = adapter


def registered_product_types() -> list[str]:
    """The types known.

    Returns:
        Their names, sorted.
    """
    return sorted(_ADAPTERS)


def get_adapter(product_type: str) -> ProductAdapter:
    """The adapter of a type.

    Args:
        product_type: ``camtrapdp``, ``yolo``, ``software``, ``ai_model`` or ``image_gallery``.

    Returns:
        It.

    Raises:
        InvalidRequest: the type is not known.
    """
    try:
        return _ADAPTERS[product_type]
    except KeyError:
        raise InvalidRequest(
            f"Unknown product type {product_type!r} — no ProductAdapter registered for it "
            f"(known types: {', '.join(sorted(_ADAPTERS)) or 'none'})."
        ) from None


def metadata_path(directory: Path) -> Path:
    """Where metadata.json goes.

    Args:
        directory: The folder.

    Returns:
        The file.
    """
    return directory / METADATA_FILENAME


def write_metadata_json(directory: Path, data: dict) -> None:
    """Validates and writes metadata.json; what is written is what was given, with nothing added or moved.

    Args:
        directory: The folder.
        data: The metadata.

    Raises:
        InvalidProduct: it does not match the schema.
    """
    try:
        ProductMetadata.model_validate(data)
    except ValidationError as exc:
        raise InvalidProduct(f"metadata.json content is invalid: {exc}") from exc
    metadata_path(directory).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def read_metadata_json(directory: Path) -> dict:
    """Reads and validates metadata.json.

    Args:
        directory: The folder.

    Returns:
        Its content.

    Raises:
        NotPrepared: there is none.
        InvalidProduct: it is not JSON or does not match the schema.
    """
    path = metadata_path(directory)
    if not path.is_file():
        raise NotPrepared(
            f"{path} not found — this input was not generated by generate_metadata_json "
            "(or an earlier publish step didn't carry it forward)."
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise InvalidProduct(f"{path} is not valid JSON: {exc}") from exc
    try:
        ProductMetadata.model_validate(data)
    except ValidationError as exc:
        raise InvalidProduct(f"{path} does not match the expected metadata.json schema: {exc}") from exc
    return data


def _preserve_foreign_metadata_json(directory: Path) -> None:
    """Renames aside a metadata.json that is not ours, before writing ours.

    A cloned application may well have one of its own; it becomes ``SOURCE_metadata.json``. One that validates is ours and is left
    to be overwritten.

    Args:
        directory: The folder.
    """
    path = metadata_path(directory)
    if not path.is_file():
        return
    try:
        ProductMetadata.model_validate(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError, ValidationError):
        pass
    else:
        return  # already ours — fine to overwrite in place

    destination = directory / f"SOURCE_{METADATA_FILENAME}"
    suffix = 1
    while destination.exists():
        destination = directory / f"SOURCE_{suffix}_{METADATA_FILENAME}"
        suffix += 1
    path.rename(destination)


def generate_metadata_json(
    product_type: str, input_dir: Path, *,
    anonymize_coordinates: bool = False, coordinate_decimals: int = 2,
    randomize_media_ids: bool = False, media_id_domain: str = "localhost", work_dir: Path | None = None,
) -> dict:
    """The step before publishing: validates the raw product and writes its metadata.json.

    Every later step reads that file instead of the format underneath. The options change the product itself, once, so every export
    has them. The release of its version is checked out after the metadata is read, so a tag whose own CITATION.cff differs is not
    read again.

    Args:
        product_type: ``camtrapdp``, ``yolo``, ``software``, ``ai_model`` or ``image_gallery``.
        input_dir: The product.
        anonymize_coordinates: Round the coordinates.
        coordinate_decimals: Decimals kept.
        randomize_media_ids: Replace the media ids that are not UUIDs.
        media_id_domain: What the new ids are derived from.
        work_dir: For a Camtrap DP: an empty folder to make a copy of the package in and do everything there, so that the original
            is never changed (the images are linked, not copied). Without it, ``input_dir`` itself is changed.

    Returns:
        The metadata, and ``checked_out_tag``, which is not written. A field that could not be read is None or empty.

    Raises:
        InvalidRequest: the type is not known.
        InvalidProduct: the product does not validate.
    """
    adapter = get_adapter(product_type)
    if work_dir is not None:
        input_dir = adapter.working_copy(input_dir, work_dir)
    adapter.validate(input_dir)
    if anonymize_coordinates:
        adapter.anonymize_coordinates(input_dir, decimals=coordinate_decimals)
    if randomize_media_ids:
        adapter.randomize_media_ids(input_dir, domain=media_id_domain)
    metadata = adapter.extract_metadata(input_dir)
    checked_out_tag = adapter.checkout_release(input_dir, version=metadata.get("version"))
    # After the checkout, so that what is kept aside is what the release has, not what the default branch had.
    _preserve_foreign_metadata_json(input_dir)
    data = {"product_type": product_type, **metadata, "publish_history": []}
    if checked_out_tag:
        data["release_tag"] = checked_out_tag  # the related identifier of a software record points at it
    elif product_type == SOFTWARE and not (input_dir / ".git").exists():
        data["source_snapshot"] = True  # there is no history to look a tag in: the snapshot is the version
    write_metadata_json(input_dir, data)
    # checked_out_tag is reporting-only — never part of metadata.json's own
    # schema (ProductMetadata forbids unknown fields), just returned here so
    # callers (the web wizard, in particular) can warn when it's falsy and a
    # version WAS given, instead of silently publishing code that doesn't
    # match what's cited (see ProductAdapter.checkout_release).
    return {**data, "checked_out_tag": checked_out_tag}


def update_metadata_json(directory: Path, updates: dict) -> dict:
    """Merges what the user supplies into metadata.json.

    Args:
        directory: The folder.
        updates: The fields.

    Returns:
        The result.

    Raises:
        InvalidProduct: it does not match the schema.
    """
    data = read_metadata_json(directory)
    data.update(updates)
    write_metadata_json(directory, data)
    return data


def copy_metadata_json(input_dir: Path, output_dir: Path) -> None:
    """Carries metadata.json from one step to the next.

    Args:
        input_dir: The product.
        output_dir: To.
    """
    write_metadata_json(output_dir, read_metadata_json(input_dir))


def write_homepage(directory: Path, url: str) -> None:
    """Sets the homepage of metadata.json.

    A repository does it in mirror mode, so that a later step can find it; not in link mode, as the media are elsewhere.

    Args:
        directory: The folder.
        url: The address.
    """
    data = read_metadata_json(directory)
    data["homepage"] = url
    write_metadata_json(directory, data)


def append_publish_history(output_dir: Path, entry: dict) -> None:
    """Records what a publish step did.

    Args:
        output_dir: The export.
        entry: Repository, mode, place and output mode.
    """
    data = read_metadata_json(output_dir)
    data.setdefault("publish_history", []).append(entry)
    write_metadata_json(output_dir, data)


def zip_directory(source_dir: Path, zip_path: Path, *, exclude_names: AbstractSet[str] = frozenset()) -> None:
    """Zips every file of a folder, keeping relative paths.

    For types with no packing of their own, such as YOLO.

    Args:
        source_dir: The folder.
        zip_path: The zip, which is not packed in itself.
        exclude_names: Names left out at the top level only: deeper down they are the dataset's own.
    """
    from zipfile import ZipFile

    with ZipFile(zip_path, "w") as zf:
        for file_path in sorted(source_dir.rglob("*")):
            relative = file_path.relative_to(source_dir)
            # Generated files only exist at the top level — a same-named file
            # deeper down (statistics/README.md) is the dataset's own.
            if not file_path.is_file() or file_path == zip_path or (len(relative.parts) == 1 and file_path.name in exclude_names):
                continue
            zf.write(file_path, relative.as_posix())
