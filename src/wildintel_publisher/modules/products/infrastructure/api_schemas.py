"""The Pydantic schemas the API takes and answers with for products."""
from typing import Any, Literal, Optional

from wildintel_publisher.modules.products.infrastructure.ai_model_adapter import ModelCard
from wildintel_publisher.modules.products.infrastructure.image_gallery_adapter import GalleryCard
from pydantic import BaseModel

from wildintel_publisher.modules.products.domain.envelope import ProductType

from wildintel_publisher.modules.products.infrastructure.product import (
    ProductAuthor, ProductContributor, ProductGrant, ProductLicense, ProductReference, ProductRelatedWork,
)
from wildintel_publisher.modules.products.infrastructure.yolo_adapter import YoloEditableMetadata

from wildintel_publisher.shared.answers import Answer, ExactAnswer


class OpenFolderRequest(BaseModel):
    """A folder to open."""
    path: str


class YoloStructureCheckRequest(BaseModel):
    # The working copy a resolve-local-source call returned (see YoloService).
    """A working copy to check."""
    input_dir: str


class YoloRemoveGpsRequest(YoloStructureCheckRequest):
    """Whether to remove the GPS position from the published images; without ``remove`` it is only asked."""
    remove: Optional[bool] = None


class YoloRemoveGpsAnswer(Answer):
    """Whether the GPS position is removed."""
    remove: bool


class YoloDeepChecksRequest(YoloStructureCheckRequest):
    # Ids of yolo_adapter.DEEP_CHECKS to run over every image.
    """The deeper checks to run on it."""
    checks: list[str]
    # To keep with the session how strict each one is, and run them so the next time.
    session_task_id: Optional[str] = None
    strictness: Optional[dict[str, Literal["skip", "warn", "must"]]] = None


class RunSourceChecksRequest(YoloDeepChecksRequest):
    # Ids of the source_checks of the type to run, over the product the input_dir holds.
    """The checks of the source step of a product to run on it."""
    product_type: str


class LocalSourceResolveRequest(BaseModel):
    # Raw path the user typed/picked for a local Camtrap DP source — never
    # used directly as input_dir afterwards (see CamtrapSourceService.
    # resolve_local_camtrapdp_source): only its core files get copied into a
    # working directory the app owns, so later steps (generate-metadata's
    # anonymize/randomize, which mutate their input in place) never touch
    # this original path.
    """A local folder to take as source."""
    path: str
    # The session an earlier call for THIS SAME form already minted (see
    # CamtrapSourceService.resolve_local_source) — reused so
    # every re-resolve while the user is still typing/editing the path (see
    # the frontend's own debounced live-preview) lands in the same
    # session_dir instead of minting a fresh one per keystroke. None on the
    # very first call for a given LocalDirectoryForm instance.
    session_task_id: Optional[str] = None


class GenerateMetadataRequest(BaseModel):
    # Which ProductAdapter to validate/extract metadata
    # with — "camtrapdp" or "yolo" today (see get_adapter).
    """A product to write the metadata of."""
    input_dir: str
    product_type: ProductType
    # Camtrap DP only — rounds deployments.csv's latitude/longitude to
    # coordinate_decimals places, in input_dir itself, before metadata is
    # extracted. A privacy option for sensitive camera-trap locations,
    # applied once here (a product-level preprocessing step) so every repo
    # that later prepares its own export from this same input_dir inherits
    # the same already-anonymized coordinates automatically. See
    # wildintel_publisher.modules.products.infrastructure.common.anonymize_deployment_coordinates.
    anonymize_coordinates: bool = False
    coordinate_decimals: int = 2
    # Camtrap DP only — replaces every mediaID in media.csv (and matching
    # observations.csv references) that isn't already a UUID with one
    # derived from media_id_domain, in input_dir itself, before metadata is
    # extracted. Same "applied once here" shape as anonymize_coordinates,
    # and just as safe to call again later (a mediaID that's already a UUID
    # is left alone). See wildintel_publisher.modules.products.infrastructure.common.randomize_media_ids.
    randomize_media_ids: bool = False
    # Namespace for the UUIDs randomize_media_ids derives — typically the
    # domain of the Trapper server or public URL this product came from
    # (the wizard auto-fills this from the chosen source), so two different
    # sources' own numbering never collides. "localhost" by default for a
    # local-directory source, where there's no server domain to use.
    media_id_domain: str = "localhost"
    # The session a prior Trapper/git/archive fetch — or a Local Directory
    # resolve — started (see modules.sessions). None only for a
    # request that predates this feature. When given, flips that session's
    # own phase to "preprocessing"/"preprocessed" (see
    # ProductMetadataService.generate's router).
    session_task_id: Optional[str] = None
    # The record of publication this is a new version of, if it was started from one.
    record_id: Optional[str] = None


class UpdateMetadataRequest(BaseModel):
    # Fills in whatever generate-metadata's best-effort extraction couldn't
    # determine from the product itself (see
    # missing_required_fields) — only the fields the
    # caller actually provides get merged into the existing metadata.json.
    """What the user fills in of the metadata."""
    input_dir: str
    session_task_id: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    version: Optional[str] = None
    license: Optional[ProductLicense] = None
    authors: Optional[list[ProductAuthor]] = None
    homepage: Optional[str] = None
    # Software: what its editor writes beside the above (see ProductMetadata).
    keywords: Optional[list[str]] = None
    language: Optional[str] = None
    grants: Optional[list[ProductGrant]] = None
    references: Optional[list[ProductReference]] = None
    contact: Optional[list[ProductAuthor]] = None
    contributors: Optional[list[ProductContributor]] = None
    related_works: Optional[list[ProductRelatedWork]] = None
    repository_code: Optional[str] = None
    documentation_url: Optional[str] = None
    issue_tracker: Optional[str] = None
    development_status: Optional[str] = None
    programming_languages: Optional[list[str]] = None
    operating_systems: Optional[list[str]] = None
    requirements: Optional[list[str]] = None
    runtime_platform: Optional[list[str]] = None
    application_category: Optional[str] = None
    release_notes: Optional[str] = None
    build_instructions: Optional[str] = None
    continuous_integration: Optional[str] = None
    installation: Optional[str] = None
    usage: Optional[str] = None
    contributing: Optional[str] = None
    hardware: Optional[list[str]] = None


class UpdateDatapackageRequest(BaseModel):
    # Camtrap DP only — patches datapackage.json ITSELF (not metadata.json,
    # see UpdateMetadataRequest above) with whatever fields the caller
    # provides, only those. Meant to run BEFORE generate-metadata (see
    # /generate-metadata below): CamtrapDPAdapter.extract_metadata re-reads
    # these same fields from datapackage.json every time it runs, so
    # patching first is enough for metadata.json (and everything generated
    # from it — README.md, CITATION.cff, Zenodo/B2SHARE/HFH records) to pick
    # up the new values with no separate sync step. See
    # wildintel_publisher.modules.products.infrastructure.common.update_datapackage_fields.
    """Fields to change in datapackage.json."""
    input_dir: str
    session_task_id: Optional[str] = None
    # Data Package's own machine-readable slug identifier — distinct from
    # "title" (the human-readable one) and not part of metadata.json's own
    # schema, since nothing in the publish pipeline reads it from there.
    name: Optional[str] = None
    title: Optional[str] = None
    description: Optional[str] = None
    homepage: Optional[str] = None
    version: Optional[str] = None
    # The full contributors array, sent back as-is except for whatever the
    # wizard's "change role only" editor actually changed — each entry is
    # datapackage.json's own contributor object (title/email/organization/
    # role/...) untouched, so nothing beyond role is ever lost on round-trip.
    # Not validated against Camtrap DP's 5-value role enum here — the
    # frontend's <select> already constrains it to a valid value.
    contributors: Optional[list[dict[str, Any]]] = None


class UpdateDataYamlRequest(YoloEditableMetadata):
    # YOLO only — the working copy's own data.yaml (see
    # YoloService.resolve_local_source), never the user's
    # original. Every YoloEditableMetadata field is sent, always: an empty
    # one removes that key from data.yaml.
    """The keys to write in data.yaml."""
    input_dir: str
    session_task_id: Optional[str] = None

    def fields(self) -> YoloEditableMetadata:
        """The keys without the folder.

        Returns:
            Them.
        """
        return YoloEditableMetadata.model_validate(self.model_dump(exclude={"input_dir", "session_task_id"}))


class MetadataAnswer(Answer):
    """What a product's metadata.json says (``ProductMetadata``, which it is checked against when read). Its other keys are
    passed on."""

    product_type: str | None = None
    title: str | None = None
    description: str | None = None
    version: str | None = None
    license: ProductLicense | None = None
    authors: list[ProductAuthor] | None = None
    homepage: str | None = None


class MetadataSummaryAnswer(MetadataAnswer):
    """The summary of a product."""
    hfh_repo_id: str | None = None


class DatapackageFieldsAnswer(ExactAnswer):
    """As datapackage.json has them, whatever they are."""

    name: Any = None
    title: Any = None
    description: Any = None
    version: Any = None
    homepage: Any = None
    contributors: Any = None


class DataYamlFieldsAnswer(Answer):
    """The metadata of data.yaml as it is, with what is read of the dataset."""

    class_names: list
    split_image_counts: dict[str, int]
    warnings: list[str]


class StructureCheckAnswer(Answer):
    """One structural requirement."""
    check: str
    label: str
    ok: bool
    message: str


class StructureChecksAnswer(ExactAnswer):
    """Every structural requirement."""
    checks: list[StructureCheckAnswer]
    ok: bool


class DeepCheckAnswer(Answer):
    """One deeper check."""
    check: str
    label: str
    ok: bool
    message: str
    total: int
    failures: list[str]
    truncated: bool
    failure_message: str


class DeepChecksAnswer(ExactAnswer):
    """The deeper checks and their report."""
    results: list[DeepCheckAnswer]
    report_id: str | None


class SourceCheckAnswer(Answer):
    """A check the source step offers."""
    id: str
    label: str
    description: str
    unit: dict[str, str]
    default: Literal["skip", "warn", "must"]


class OrganizationAnswer(Answer):
    """An organisation to choose."""
    title: str
    path: str | None = None
    email: str | None = None


class AuthorAnswer(Answer):
    """An author to add."""
    name: str
    affiliation: str | None = None
    orcid: str | None = None
    ror: str | None = None


class UpdateModelCardRequest(BaseModel):
    """What to write in the model.yaml of a working copy."""

    input_dir: str
    card: ModelCard


class ModelWeightsAnswer(ExactAnswer):
    """One file of weights."""

    name: str
    size: int


class ModelCardAnswer(ExactAnswer):
    """What the editor of a model shows."""

    card: ModelCard
    weights: list[ModelWeightsAnswer]



class UpdateGalleryCardRequest(BaseModel):
    """What to write in the gallery.yaml of a working copy."""

    input_dir: str
    card: GalleryCard


class GalleryImagesAnswer(ExactAnswer):
    """The images of a gallery in numbers."""

    count: int
    size: int
    with_gps: int


class GalleryCardAnswer(ExactAnswer):
    """What the editor of a gallery shows."""

    card: GalleryCard
    images: GalleryImagesAnswer


class CompletenessFindingAnswer(ExactAnswer):
    """What one check found."""

    level: Literal["required", "recommended", "advanced"]
    key: str
    label: str
    present: bool


class CompletenessLevelAnswer(ExactAnswer):
    """How many checks of a level the product meets."""

    level: Literal["required", "recommended", "advanced"]
    met: int
    total: int


class CompletenessAnswer(ExactAnswer):
    """How complete the description of a product is at each level, and what it lacks."""

    levels: list[CompletenessLevelAnswer]
    findings: list[CompletenessFindingAnswer]


class GalleryCatalogAnswer(ExactAnswer):
    """The catalog.csv of a gallery and the images it can describe."""

    known: dict[str, str]
    rows: list[dict[str, str]]
    images: list[str]


class UpdateGalleryCatalogRequest(BaseModel):
    """What the editor of the catalog writes."""

    input_dir: str
    rows: list[dict[str, str]]


class PublicationCheckAnswer(ExactAnswer):
    """One thing a Camtrap DP must fix, or should, before it is published."""

    severity: Literal["error", "warning"]
    code: str
    message: str


class PublicationChecksAnswer(ExactAnswer):
    """What the checks before publishing a Camtrap DP found."""

    errors: int
    warnings: int
    checks: list[PublicationCheckAnswer]
