"""What products offers the other modules of its files."""
from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, Callable, Optional, Protocol


class PackageMedia(ABC):
    """The images of a Camtrap DP package."""

    @abstractmethod
    def has_media_table(self, package_dir: Path) -> bool:
        """Whether the package has a media.csv."""

    @abstractmethod
    def download_public(
        self, package_dir: Path, *, source_dir: Path, retry_attempts: int, retry_wait_seconds: float, workers: int,
    ) -> list[tuple[str, str]]:
        """Brings the public images media.csv lists into the package; relative paths are read from `source_dir`.
        Returns the (file name, reason) of the ones it could not get."""

    @abstractmethod
    def downloaded(self, package_dir: Path) -> list[Path]:
        """The image files the package holds."""

    @abstractmethod
    def content_hash(self, path: Path) -> str:
        """The SHA-1 of the bytes of a file."""

    @abstractmethod
    def point_to(self, package_dir: Path, content_hashes: dict[str, str], url_for_hash: Callable[[str], str]) -> int:
        """Sets in media.csv the public URL of every file with a hash; returns how many rows changed."""


class CamtrapArchive(ABC):
    """A Camtrap DP package inside a zip."""

    @abstractmethod
    def validate(self, zip_path: Path) -> list[str]:
        """Checks the package against the official schema, as it is (nothing is patched in), and returns the filePath
        of every row of its media.csv. Raises RuntimeError if it is not a valid package."""


class ExportCitation(ABC):
    """The citation of an export already prepared: its CITATION.cff, README.md and checksums."""

    @abstractmethod
    def exists(self, export_dir: Path) -> bool:
        """Whether the export has a CITATION.cff."""

    @abstractmethod
    def cite_doi(self, export_dir: Path, *, doi: str, url: str, description: str, checksums_path: Path | None = None) -> None:
        """Writes the DOI in CITATION.cff and its address in the README's citation, and updates the checksums of the
        files that changed (by default those beside them)."""

    @abstractmethod
    def published_files(self, export_dir: Path, *, checksums_path: Path | None = None) -> list[tuple[str, Path]]:
        """The (name, path) of the files `cite_doi` may change that are there."""


class PackageFiles(ABC):
    """The core files of a Camtrap DP package just obtained."""

    @abstractmethod
    def copy_core(self, source_dir: Path, target_dir: Path) -> None:
        """Copies datapackage.json and its tables, no media."""

    @abstractmethod
    def decompress(self, package_dir: Path) -> None:
        """Unpacks the tables that come gzipped."""

    @abstractmethod
    def fix_license(self, package_dir: Path, *, license_id: str, license_name: str | None, license_url: str | None) -> None:
        """Puts this license in the scopes that have no real one."""

    @abstractmethod
    def validate(self, package_dir: Path) -> None:
        """Raises RuntimeError if the package does not pass the Camtrap DP schema."""

    @abstractmethod
    def root(self, directory: Path) -> Path:
        """The folder holding datapackage.json under `directory`."""


class CitationTexts(Protocol):
    """What no product format says, taken from each repository's settings."""

    message: str | None
    repository_code: str | None


class ProductExport(ABC):
    """The export of a product, as a repository publishes it: its files, its metadata.json and the documents written
    beside them. `product_type` is the one metadata.json says."""

    @abstractmethod
    def metadata(self, directory: Path) -> dict:
        """The content of metadata.json."""

    @abstractmethod
    def always_mirrors(self, product_type: str) -> bool:
        """Whether this type has nowhere else to link its media to."""

    @abstractmethod
    def ensure_output_dir(self, output_dir: Path, *, overwrite: bool) -> None:
        """Creates it; raises RuntimeError if it has content and `overwrite` is False."""

    @abstractmethod
    def copy_product(
        self, input_dir: Path, export_dir: Path, *, product_type: str, mirror: bool, image_timeout: int,
        media_dir: Path | None = None, media_cache_dir: Path | None = None, media_in_place: bool = False,
    ) -> None:
        """The product's files (its media too if `mirror`) and metadata.json. `media_in_place`: the media of a type that
        ends up zipped are read from where they are, not copied first."""

    @abstractmethod
    def shard_for_hub(self, export_dir: Path) -> tuple[list[str], int]:
        """YOLO: spreads the splits over the Hub's limit of files per folder and writes its image index. Returns the
        splits spread and the limit."""

    @abstractmethod
    def write_readme(self, export_dir: Path, product_type: str, context: dict) -> Path:
        """README.md from the body template of the type, with `context` and what the type itself adds."""

    @abstractmethod
    def write_license(self, export_dir: Path, product_type: str, license: dict) -> None: ...

    @abstractmethod
    def write_citation(
        self, export_dir: Path, *, title: str, message: str | None, authors: list, contact: list, version: str, date_released: str,
        license_id: str, repository_code: str | None, publisher: dict | None, copyright_holders: list[str],
    ) -> None: ...

    @abstractmethod
    def bundle_local_zip(self, input_dir: Path, export_dir: Path, product_type: str, name: str, *, embed_images: bool) -> None: ...

    @abstractmethod
    def write_remote_zip(self, export_dir: Path) -> None:
        """The zip of a Camtrap DP with media.csv as it is."""

    @abstractmethod
    def write_checksums(self, export_dir: Path) -> None: ...

    @abstractmethod
    def link_media_to_hub(self, export_dir: Path, product_type: str, repo_id: str) -> int:
        """Points the media references to their files on the Hub; returns how many."""

    @abstractmethod
    def write_homepage(self, export_dir: Path, url: str) -> None: ...

    @abstractmethod
    def copy_core(self, export_dir: Path, target_dir: Path, product_type: str) -> None:
        """The product's own files and metadata.json, without what a repository adds."""

    @abstractmethod
    def sha256(self, path: Path) -> str: ...

    @abstractmethod
    def fit_images(self, export_dir: Path, *, target_bytes: int, min_edge: int) -> None:
        """Shrinks the images of the export, all alike, if together they threaten to pass `target_bytes`."""

    @abstractmethod
    def planned_zip_size(self, export_dir: Path) -> int:
        """YOLO: what the zip of the export would weigh, before writing it."""

    @abstractmethod
    def check_repository_limits(
        self, export_dir: Path, *, repository: str, max_record_bytes: int | None, max_files: int | None,
        max_file_bytes: int | None, planned: list[tuple[str, int]] | None = None,
    ) -> None:
        """Raises RuntimeError if what would be uploaded, plus the `planned` (name, size) files, breaks the limits."""

    @abstractmethod
    def drop_zipped_sources(self, export_dir: Path, product_type: str, metadata: dict, zip_name: str) -> None:
        """Removes the loose files a self-contained zip already holds."""

    @abstractmethod
    def add_identifier(
        self, citation_path: Path, *, value: str, kind: str, url: str | None, description: str, allow_as_primary: bool = True,
    ) -> bool:
        """Writes a DOI or PID in a CITATION.cff; True if the file changed."""

    @abstractmethod
    def set_readme_citation_url(self, readme_path: Path, url: str) -> bool:
        """Replaces the address in the README's "## Citation"; True if it changed."""

    @abstractmethod
    def update_checksums(self, checksums_path: Path, changed: dict[str, Path]) -> bool:
        """Hashes anew only the entries of these files in a checksums file, whose other files may not be here."""

    @abstractmethod
    def citation_versions(self, urls: dict[str, str]) -> dict[str, str]:
        """{key: URL of a CITATION.cff} -> {key: its version}; those unreachable are left out."""


class RecordFiles(ABC):
    """The folder a record is built in, with the file that remembers which record it is."""

    @abstractmethod
    def is_directory(self, path: Path) -> bool: ...

    @abstractmethod
    def is_file(self, path: Path) -> bool: ...

    @abstractmethod
    def read_record(self, output_dir: Path, name: str) -> dict | None: ...

    @abstractmethod
    def write_record(self, output_dir: Path, name: str, record: dict) -> None: ...

    @abstractmethod
    def files(self, directory: Path) -> list[Path]:
        """The files at the top of a folder, in order."""

    @abstractmethod
    def size(self, path: Path) -> int: ...

    @abstractmethod
    def replace_text(self, path: Path, old: str, new: str) -> None:
        """Does nothing if there is no such file."""

    @abstractmethod
    def set_notes(self, citation_path: Path, notes: str) -> None: ...

    @abstractmethod
    def copy_present(self, names: list[str], source_dir: Path, target_dir: Path) -> None: ...

    @abstractmethod
    def scratch_folder(self, prefix: str) -> AbstractContextManager[Path]:
        """A folder that is removed afterwards."""


class ProductMetadataService(ABC):
    """The metadata.json of a product, whatever its type, and the datapackage.json of a Camtrap DP."""

    @abstractmethod
    def product_types(self) -> list[str]: ...

    @abstractmethod
    def generate(
        self, product_type: str, input_dir: Path, *, anonymize_coordinates: bool = False, coordinate_decimals: int = 2,
        randomize_media_ids: bool = False, media_id_domain: str = "localhost",
    ) -> dict:
        """Validates the raw product and writes metadata.json with what can be read from it, once, before publishing.
        The options (Camtrap DP only) change the product itself, so every later export has them: coordinates rounded to
        `coordinate_decimals`, and media ids that are not UUIDs replaced by ones derived from `media_id_domain`.

        Raises:
            RuntimeError: the product does not validate.
        """

    @abstractmethod
    def read(self, input_dir: Path) -> dict:
        """Raises RuntimeError if there is no valid metadata.json."""

    @abstractmethod
    def update(self, input_dir: Path, updates: dict) -> dict:
        """Merges what the user supplies into metadata.json."""

    @abstractmethod
    def summary(self, input_dir: Path) -> dict:
        """The main fields, with "hfh_repo_id" if the homepage is a Hugging Face dataset. Raises FileNotFoundError."""

    @abstractmethod
    def read_datapackage_fields(self, input_dir: Path) -> dict:
        """From datapackage.json itself, before there is a metadata.json."""

    @abstractmethod
    def update_datapackage(self, input_dir: Path, updates: dict) -> None:
        """Patches datapackage.json; before `generate`, which reads it from there."""

    @abstractmethod
    def datapackage_path(self, input_dir: Path) -> Path:
        """Raises FileNotFoundError if there is none."""

    @abstractmethod
    def open_folder(self, path: Path) -> None:
        """In the system's file manager (the app runs on the user's machine). Raises FileNotFoundError."""


class YoloService(ABC):
    """A local YOLO dataset: it is never modified, only a session's working copy of its data.yaml."""

    @abstractmethod
    def resolve_local_source(self, path: str, *, task_id: str | None = None) -> dict[str, Any]:
        """Makes or refreshes the working copy: {"status", "workingDir", "sourceDir", "taskId", "error"}."""

    @abstractmethod
    def read_data_yaml_fields(self, input_dir: Path) -> dict[str, Any]:
        """The editable keys, the classes, images per split and warnings. Raises RuntimeError."""

    @abstractmethod
    def update_data_yaml(self, input_dir: Path, fields: Any) -> None:
        """Writes the edited keys in the working copy's data.yaml, before the metadata is generated."""

    @abstractmethod
    def structure_checks(self, input_dir: Path) -> dict[str, Any]:
        """{"checks", "ok"}: each structural requirement of a YOLO dataset."""

    @abstractmethod
    def run_deep_checks(self, input_dir: Path, checks: list[str]) -> dict[str, Any]:
        """Over every image, keeping a report: {"results", "report_id"}. Raises RuntimeError."""


class ProductStore(ABC):
    """Products on disk."""

    @abstractmethod
    def product_types(self) -> list[str]: ...

    @abstractmethod
    def generate_metadata(self, product_type: str, input_dir: Path, **options: Any) -> dict: ...

    @abstractmethod
    def read_metadata(self, input_dir: Path) -> dict: ...

    @abstractmethod
    def has_metadata(self, input_dir: Path) -> bool: ...

    @abstractmethod
    def update_metadata(self, input_dir: Path, updates: dict) -> dict: ...

    @abstractmethod
    def read_datapackage(self, input_dir: Path) -> dict: ...

    @abstractmethod
    def update_datapackage(self, input_dir: Path, updates: dict) -> None: ...

    @abstractmethod
    def datapackage_path(self, input_dir: Path) -> Path: ...


class Desktop(ABC):
    @abstractmethod
    def open_folder(self, path: Path) -> None: ...


class YoloDatasets(ABC):
    """YOLO datasets on disk. Methods raise RuntimeError on one that cannot be read."""

    @abstractmethod
    def create_working_copy(self, source: Path, target: Path) -> Path: ...

    @abstractmethod
    def check(self, dataset: Path) -> list[str]:
        """The warnings of a valid dataset."""

    @abstractmethod
    def class_names(self, dataset: Path) -> Any: ...

    @abstractmethod
    def split_image_counts(self, dataset: Path) -> dict: ...

    @abstractmethod
    def read_fields(self, dataset: Path) -> dict: ...

    @abstractmethod
    def update_fields(self, dataset: Path, fields: Any) -> None: ...

    @abstractmethod
    def structure_checks(self, dataset: Path) -> list[dict]: ...

    @abstractmethod
    def deep_checks(self, dataset: Path, checks: list[str]) -> list[dict]: ...

    @abstractmethod
    def root(self, dataset: Path) -> Path:
        """Where the images and labels of a working copy really are."""


class ProductAdapter(ABC):
    """One implementation per product type. All paths are real directories
    on disk; all methods are synchronous (called from a background thread by
    the web backend, same as the rest of the publish pipeline)."""

    product_type: str
    # True when Mirror and Link can't mean anything different for this
    # product (YOLO: its images are plain local files, with no external
    # host a Link-mode export could point at instead) — every repo's
    # prepare/upload then always behaves as Mirror, whatever was asked for.
    always_mirror: bool

    @abstractmethod
    def validate(self, input_dir: Path) -> None:
        """Raises RuntimeError if input_dir doesn't look like a valid
        product of this type."""

    @abstractmethod
    def extract_metadata(self, input_dir: Path) -> dict:
        """Returns {"title", "description", "version", "license" (id/name/url
        dict), "authors" (list of {name, affiliation}), "homepage"} — called
        once, right after the product is obtained, to seed metadata.json.

        Raises:
            RuntimeError: if a required field (title/description/license/
            authors) can't be determined from the product.
        """

    @abstractmethod
    def checkout_release(self, input_dir: Path, *, version: Optional[str]) -> Optional[str]:
        """Best-effort: if this product type's raw source is a git checkout
        and `version` matches an available tag, switches input_dir to that
        exact tag before anything gets packaged — so what gets published
        actually matches the version metadata.json ends up citing, instead
        of whatever the default branch's HEAD happened to be at clone time.
        Called once (see generate_metadata_json), right after
        extract_metadata (which is what determined `version` in the first
        place). No-op for product types with nothing analogous — only
        SoftwareAdapter's raw source is a git checkout in this pipeline's
        sense.

        Returns:
            The tag actually checked out, or None — either because this
            product type has nothing analogous, `version` was empty, or (for
            SoftwareAdapter specifically) no git tag matched it, so the
            default branch's latest commit was left in place instead.
            generate_metadata_json surfaces this (as "checked_out_tag", never
            persisted to metadata.json itself) so the web wizard can warn
            when it's falsy and a version WAS given — the CLI already prints
            its own warning for that case directly."""

    @abstractmethod
    def prepare(
        self, input_dir: Path, output_dir: Path, *, mirror: bool, image_timeout: int,
        media_dir: Optional[Path] = None, media_cache_dir: Optional[Path] = None,
    ) -> None:
        """Copies/generates this product type's own files into output_dir
        (already created) — the product-specific equivalent of what used to
        be prepare_hfh_export's file-copy/media-filter/image-mirror section.

        media_dir, when given, is where any large media referenced by
        relative path should actually be read from during the mirror step —
        distinct from input_dir when input_dir is itself just a working copy
        of the small core files (see CamtrapDPAdapter, the only adapter that
        currently uses it; others accept and ignore it).

        media_cache_dir, when given, is a directory shared across every repo
        of ONE multi-repo publish (see PublishingService) where
        each media file is checked/downloaded/copied only once per session,
        then hardlinked from there into every repo's own output_dir — see
        common.download_public_images's own docstring for why that never
        duplicates disk space, and why it's still safe against each repo's
        own later in-place resizing. Only CamtrapDPAdapter currently uses
        it; others accept and ignore it, same as media_dir."""

    @abstractmethod
    def anonymize_coordinates(self, input_dir: Path, *, decimals: int) -> None:
        """Mutates `input_dir` in place, rounding whatever GPS coordinates
        this product type has to `decimals` places — a privacy option for
        sensitive locations, applied once (see generate_metadata_json) as a
        product-level preprocessing step, before any repo-specific prepare
        even runs. Only means anything to CamtrapDPAdapter (rounds
        deployments.csv's latitude/longitude — see
        common.anonymize_deployment_coordinates); other product types accept
        and ignore it, having no coordinates of their own."""

    @abstractmethod
    def randomize_media_ids(self, input_dir: Path, *, domain: str = "localhost") -> None:
        """Mutates `input_dir` in place, replacing any mediaID that isn't
        already a valid UUID with one deterministically derived from
        `domain` (see common.randomize_media_ids) — a uniqueness/privacy
        option so published mediaIDs don't leak whatever numbering
        convention the original export used, and stay collision-free
        against another source's own numbering (distinguished by `domain`)
        if this data is later merged with another project's/repository's.
        Applied once (see generate_metadata_json) as a product-level
        preprocessing step, before any repo-specific prepare even runs.
        Only means anything to CamtrapDPAdapter; other product types accept
        and ignore it, having no mediaID of their own."""

    @abstractmethod
    def extract_core_files(self, output_dir: Path, target_dir: Path) -> None:
        """Copies just this product type's own files out of an
        already-prepared output_dir (which also has repo-specific extras —
        README.md, LICENSE, CITATION.cff, checksums, images/, zip...) into
        target_dir — used by output_mode='prepared' (see
        HFHService/ZenodoService/B2ShareService's copy of the prepared output
        in the web backend) so the next repo in the publish order gets back
        a clean copy of the product, with this step's modifications applied
        (e.g. private media filtered out), and none of this repo's extras."""

    @abstractmethod
    def link_media_to_hfh(self, output_dir: Path, hfh_repo_id: str) -> int:
        """Rewrites whatever this product type has as "where the media
        lives" to the predictable URL pattern of an HFH repo (its own,
        freshly published one — hfh.py's mirror-mode upload — or an
        external, already-published one — zenodo.py/b2share.py's link mode).
        No-op (returns 0) for product types with no such remote reference to
        rewrite (e.g. media that isn't referenced by URL at all)."""

    @abstractmethod
    def bundle_local_zip(self, input_dir: Path, output_dir: Path, zip_path: Path, *, embed_images: bool) -> None:
        """Writes a single self-contained zip of this product's own files —
        for repos like Zenodo that don't host folder structures. `input_dir`
        is the original, untouched product (before this repo's own prepare()
        ran) — only SoftwareAdapter reads from it directly, zipping the raw
        clone's own files under their real names instead of output_dir's
        already-processed (SOURCE_-renamed) copies, since a whole-repo
        mirror has nothing meaningful prepare() needs to transform first
        (unlike Camtrap DP's private-media filtering/image download, which
        must run before anything gets zipped). Every other adapter zips
        output_dir exactly as before, ignoring input_dir entirely."""

    @abstractmethod
    def readme_context(self, output_dir: Path) -> dict:
        """Extra template variables specific to this product type's own
        file structure/content — merged into the repo-generic README
        context (title, description, version, license_id, apa_citation,
        repo_id...) before rendering. {} for product types whose README
        template needs nothing beyond the generic context."""
