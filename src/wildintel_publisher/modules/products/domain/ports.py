"""What products offers the other modules of its files."""
from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, Callable, Optional, Protocol
from wildintel_publisher.modules.products.domain.camtrapdp_checks import Check
from wildintel_publisher.modules.products.domain.completeness import Finding
from wildintel_publisher.shared.documents import Document


class PackageMedia(ABC):
    """The images of a Camtrap DP package."""

    @abstractmethod
    def has_media_table(self, package_dir: Path) -> bool:
        """Whether the package has a media.csv.

        Args:
            package_dir: The folder of the package.

        Returns:
            True when it does.
        """

    @abstractmethod
    def download_public(
        self, package_dir: Path, *, source_dir: Path, retry_attempts: int, retry_wait_seconds: float, workers: int,
    ) -> list[tuple[str, str]]:
        """Brings into the package the public images media.csv lists.

        Args:
            package_dir: The folder of the package.
            source_dir: Where relative paths are read from.
            retry_attempts: Tries in all of each download.
            retry_wait_seconds: Base wait between tries.
            workers: How many at once.

        Returns:
            The (file name, reason) of the ones it could not get.
        """

    @abstractmethod
    def downloaded(self, package_dir: Path) -> list[Path]:
        """The image files the package holds.

        Args:
            package_dir: The folder of the package.

        Returns:
            Their paths, sorted.
        """

    @abstractmethod
    def content_hash(self, path: Path) -> str:
        """The SHA-1 of the bytes of a file.

        Args:
            path: The file.

        Returns:
            It, in hexadecimal.
        """

    @abstractmethod
    def build_remote_zip(self, package_dir: Path, work_dir: Path) -> Document:
        """Builds the zip that GBIF reads from the package, in a folder of its own: the package is not changed.

        Only the public media and their observations remain, the package is checked against the Camtrap DP schema, and what GBIF
        would silently drop is looked for: a ``filePath`` that is not a public ``http(s)`` address, a repeated identifier…

        Args:
            package_dir: The folder of the package, with its images already hosted.
            work_dir: An empty folder to build it in.

        Returns:
            ``zip`` (its path), ``name`` and ``version`` (of ``datapackage.json``), ``errors`` (what GBIF would refuse or silently
            drop) and ``warnings``.

        Raises:
            InvalidProduct: There is no datapackage.json, or it does not pass the schema.
        """

    @abstractmethod
    def distinct_file_names(self, package_dir: Path) -> bytes | None:
        """Gives its own ``fileName`` in media.csv to each image, as images are kept and addressed by name.

        Args:
            package_dir: The folder of the package.

        Returns:
            The table as it was, if it was changed; else None.
        """

    @abstractmethod
    def restore_table(self, package_dir: Path, table: bytes) -> None:
        """Puts media.csv back as ``distinct_file_names`` found it.

        Args:
            package_dir: The folder of the package.
            table: What it returned.
        """

    @abstractmethod
    def public_rows(self, package_dir: Path) -> list[dict[str, str]]:
        """The public rows of media.csv.

        Args:
            package_dir: The folder of the package.

        Returns:
            Each row with ``mediaID``, ``fileName`` and ``filePath``, as they are now: ask before the addresses change.
        """

    @abstractmethod
    def sha256(self, path: Path) -> str:
        """The SHA-256 of the bytes of a file.

        Args:
            path: The file.

        Returns:
            It, in hexadecimal.
        """

    @abstractmethod
    def write_manifest(self, package_dir: Path, manifest: Document) -> Path:
        """Writes the record of where each image went, to be published with the package.

        Args:
            package_dir: The folder of the package.
            manifest: What to write.

        Returns:
            The file it wrote.
        """

    @abstractmethod
    def point_to(self, package_dir: Path, content_hashes: dict[str, str], url_for_hash: Callable[[str], str]) -> int:
        """Sets in media.csv the public URL of every file with a hash.

        Args:
            package_dir: The folder of the package.
            content_hashes: The hash of each file name.
            url_for_hash: Gives the URL of a hash.

        Returns:
            How many rows changed.
        """


class CamtrapArchive(ABC):
    """A Camtrap DP package inside a zip."""

    @abstractmethod
    def validate(self, zip_path: Path) -> list[str]:
        """Checks the package against the official schema, as it is: nothing is patched in.

        Args:
            zip_path: The zip.

        Returns:
            The ``filePath`` of every row of its media.csv.

        Raises:
            InvalidProduct: it is not a valid package.
        """


class ExportCitation(ABC):
    """The citation of an export already prepared: its CITATION.cff, README.md and checksums."""

    @abstractmethod
    def exists(self, export_dir: Path) -> bool:
        """Whether the export has a CITATION.cff.

        Args:
            export_dir: The folder of the export.

        Returns:
            True when it does.
        """

    @abstractmethod
    def cite_doi(self, export_dir: Path, *, doi: str, url: str, description: str, checksums_path: Path | None = None) -> None:
        """Writes a DOI in CITATION.cff and its address in the README's citation, and updates the checksums of what changed.

        Args:
            export_dir: The folder of the export.
            doi: The DOI.
            url: Its address.
            description: What it is.
            checksums_path: The checksums file; the one of the export by default.
        """

    @abstractmethod
    def published_files(self, export_dir: Path, *, checksums_path: Path | None = None) -> list[tuple[str, Path]]:
        """The files ``cite_doi`` may change that are there.

        Args:
            export_dir: The folder of the export.
            checksums_path: The checksums file, if elsewhere.

        Returns:
            Their (name, path).
        """


class PackageFiles(ABC):
    """The core files of a Camtrap DP package just obtained."""

    @abstractmethod
    def copy_core(self, source_dir: Path, target_dir: Path) -> None:
        """Copies datapackage.json and its tables, no media.

        Args:
            source_dir: From.
            target_dir: To.
        """

    @abstractmethod
    def decompress(self, package_dir: Path) -> None:
        """Unpacks the tables that come gzipped.

        Args:
            package_dir: The folder of the package.
        """

    @abstractmethod
    def fix_license(self, package_dir: Path, *, license_id: str, license_name: str | None, license_url: str | None) -> None:
        """Puts a licence in the scopes that have no real one.

        Args:
            package_dir: The folder of the package.
            license_id: The licence.
            license_name: Its name.
            license_url: Its address.
        """

    @abstractmethod
    def validate(self, package_dir: Path) -> None:
        """Checks a package against the Camtrap DP schema.

        Args:
            package_dir: The folder of the package.

        Raises:
            InvalidProduct: it does not pass.
        """

    @abstractmethod
    def root(self, directory: Path) -> Path:
        """The folder that holds datapackage.json.

        Args:
            directory: Where to look.

        Returns:
            It.
        """


class CitationTexts(Protocol):
    """What no format of product says, taken from the settings of each repository.

    Attributes:
        message: The message of the citation.
        repository_code: Address of the source code.
    """

    message: str | None
    repository_code: str | None


class ProductExport(ABC):
    """The export of a product as a repository publishes it: its files, its metadata.json and the documents written
    beside them. ``product_type`` is the one metadata.json says.
    """

    @abstractmethod
    def metadata(self, directory: Path) -> Document:
        """The content of metadata.json.

        Args:
            directory: The folder.

        Returns:
            It, validated.

        Raises:
            NotPrepared: there is none.
            InvalidProduct: it cannot be read or does not match its schema.
        """

    @abstractmethod
    def always_mirrors(self, product_type: str) -> bool:
        """Whether a type has nowhere else to link its media to.

        Args:
            product_type: ``camtrapdp``, ``yolo`` or ``software``.

        Returns:
            True when so.
        """

    @abstractmethod
    def ensure_output_dir(self, output_dir: Path, *, overwrite: bool, source: Path | None = None, media_dir: Path | None = None) -> None:
        """Makes the folder of an export.

        Args:
            output_dir: The folder.
            overwrite: Whether it may have content. What an earlier export wrote there is removed first.
            source: The folder of the product: nothing is removed if it is this one or is inside it.
            media_dir: Where the images are, protected the same way.

        Raises:
            NotPrepared: it has content and ``overwrite`` is False.
        """

    @abstractmethod
    def copy_product(
        self, input_dir: Path, export_dir: Path, *, product_type: str, mirror: bool, image_timeout: int,
        media_dir: Path | None = None, media_cache_dir: Path | None = None, media_in_place: bool = False,
    ) -> None:
        """Copies the product's files and metadata.json, and its media in mirror mode.

        Args:
            input_dir: The product.
            export_dir: The folder of the export.
            product_type: ``camtrapdp``, ``yolo`` or ``software``.
            mirror: Whether the media go too.
            image_timeout: Seconds to wait for one image.
            media_dir: Where the local images really are.
            media_cache_dir: Keeps each image for the other repositories.
            media_in_place: For a type that ends up zipped: read the media where they are instead of copying them first.
        """

    @abstractmethod
    def shard_for_hub(self, export_dir: Path) -> tuple[list[str], int]:
        """YOLO: spreads the splits under the Hub's limit of files per folder and writes its image index.

        Args:
            export_dir: The folder of the export.

        Returns:
            The splits spread, and the limit.
        """

    @abstractmethod
    def write_readme(self, export_dir: Path, product_type: str, context: Document) -> Path:
        """Writes README.md from the template of the type.

        Args:
            export_dir: The folder of the export.
            product_type: ``camtrapdp``, ``yolo`` or ``software``.
            context: The values of the template; the type adds its own.

        Returns:
            The file.
        """

    @abstractmethod
    def write_license(self, export_dir: Path, product_type: str, license: Document) -> None:
        """Writes LICENSE.

        Args:
            export_dir: The folder of the export.
            product_type: ``camtrapdp``, ``yolo`` or ``software``.
            license: Its ``id``, ``name`` and ``url``.
        """

    @abstractmethod
    def write_citation(
        self, export_dir: Path, *, title: str, message: str | None, authors: list[Document], contact: list[Document], version: str, date_released: str,
        license_id: str, repository_code: str | None, publisher: Document | None, copyright_holders: list[str],
        keywords: list[str] | None = None, product_type: str | None = None,
    ) -> None:
        """Writes CITATION.cff.

        Args:
            export_dir: The folder of the export.
            title: Title.
            message: The message of the citation.
            authors: Authors.
            contact: Contacts.
            version: Version.
            date_released: Date, ``YYYY-MM-DD``.
            license_id: Licence.
            repository_code: Address of the source code.
            publisher: The publisher, or None.
            copyright_holders: Who holds the rights.
            keywords: Its keywords; left out if none.

        Raises:
            InvalidProduct: what results is not a valid citation.
        """

    @abstractmethod
    def bundle_local_zip(self, input_dir: Path, export_dir: Path, product_type: str, name: str, *, embed_images: bool) -> None:
        """Writes the self-contained zip of the product.

        Args:
            input_dir: The product.
            export_dir: The folder of the export.
            product_type: ``camtrapdp``, ``yolo`` or ``software``.
            name: Name of the zip.
            embed_images: Whether the images go inside.
        """

    @abstractmethod
    def write_remote_zip(self, export_dir: Path) -> None:
        """Writes the zip of a Camtrap DP with media.csv as it is.

        Args:
            export_dir: The folder of the export.
        """

    def record_summary(self, export_dir: Path, product_type: str) -> str:
        """What the page of a record says of the product beyond its description, as HTML.

        Args:
            export_dir: The folder of the export, already prepared.
            product_type: The type of the product.

        Returns:
            The HTML; empty for a type with nothing to add.
        """
        return ""

    def write_documentation(self, export_dir: Path, product_type: str, folder: str = "") -> list[str]:
        """Writes the documents that go beside the README of a record, such as the quality report of a dataset.

        Args:
            export_dir: The folder of the export.
            product_type: The type of the product.
            folder: A subfolder of the export for them, for a repository that keeps folders; none to leave them beside the README.

        Returns:
            The names of the files written; none for a type without documents.
        """
        return []

    @abstractmethod
    def write_checksums(self, export_dir: Path) -> None:
        """Writes the checksums of the files of an export.

        Args:
            export_dir: The folder of the export.
        """

    @abstractmethod
    def link_media_to_hub(self, export_dir: Path, product_type: str, repo_id: str) -> int:
        """Points the media references to their files on the Hub.

        Args:
            export_dir: The folder of the export.
            product_type: ``camtrapdp``, ``yolo`` or ``software``.
            repo_id: The dataset, ``owner/name``.

        Returns:
            How many changed.
        """

    @abstractmethod
    def write_homepage(self, export_dir: Path, url: str) -> None:
        """Sets the homepage of metadata.json.

        Args:
            export_dir: The folder of the export.
            url: The address.
        """

    @abstractmethod
    def copy_core(self, export_dir: Path, target_dir: Path, product_type: str) -> None:
        """Copies the product's own files and metadata.json, without what a repository adds.

        Args:
            export_dir: The folder of the export.
            target_dir: To.
            product_type: ``camtrapdp``, ``yolo`` or ``software``.
        """

    @abstractmethod
    def sha256(self, path: Path) -> str:
        """The SHA-256 of a file.

        Args:
            path: The file.

        Returns:
            It, in hexadecimal.
        """

    @abstractmethod
    def fit_images(self, export_dir: Path, *, target_bytes: int, min_edge: int) -> None:
        """Shrinks all the images alike if together they threaten to pass a size.

        Args:
            export_dir: The folder of the export.
            target_bytes: The size.
            min_edge: No image is made smaller than this on its shorter side.
        """

    @abstractmethod
    def planned_zip_size(self, export_dir: Path) -> int:
        """YOLO: what the zip would weigh, before writing it.

        Args:
            export_dir: The folder of the export.

        Returns:
            Bytes.
        """

    @abstractmethod
    def check_repository_limits(
        self, export_dir: Path, *, repository: str, max_record_bytes: int | None, max_files: int | None,
        max_file_bytes: int | None, planned: list[tuple[str, int]] | None = None,
    ) -> None:
        """Checks what would be uploaded against the limits of a repository.

        Args:
            export_dir: The folder of the export.
            repository: Its name, for the message.
            max_record_bytes: Of the whole record; None for no limit.
            max_files: Number of files; None for no limit.
            max_file_bytes: Of one file; None for no limit.
            planned: (name, size) of files not written yet.

        Raises:
            LimitExceeded: a limit is passed.
        """

    @abstractmethod
    def drop_zipped_sources(self, export_dir: Path, product_type: str, metadata: Document, zip_name: str) -> None:
        """Removes the loose files a self-contained zip already holds.

        Args:
            export_dir: The folder of the export.
            product_type: ``camtrapdp``, ``yolo`` or ``software``.
            metadata: The metadata.
            zip_name: Name of the zip.
        """

    @abstractmethod
    def add_identifier(
        self, citation_path: Path, *, value: str, kind: str, url: str | None, description: str, allow_as_primary: bool = True,
    ) -> bool:
        """Writes a DOI or PID in a CITATION.cff.

        Args:
            citation_path: The file.
            value: The identifier.
            kind: ``doi``, or another.
            url: Its address.
            description: What it is.
            allow_as_primary: Whether it may be the main one.

        Returns:
            Whether the file changed.
        """

    @abstractmethod
    def set_readme_citation_url(self, readme_path: Path, url: str) -> bool:
        """Replaces the address in the README's "## Citation".

        Args:
            readme_path: The README.
            url: The address.

        Returns:
            Whether it changed.
        """

    @abstractmethod
    def update_checksums(self, checksums_path: Path, changed: dict[str, Path]) -> bool:
        """Hashes anew the entries of some files in a checksums file, whose other files may not be here.

        Args:
            checksums_path: The checksums file.
            changed: The path of each file, by its name there.

        Returns:
            Whether it changed.
        """

    @abstractmethod
    def citation_versions(self, urls: dict[str, str]) -> dict[str, str]:
        """The versions some published citations say.

        Args:
            urls: The address of a CITATION.cff by key.

        Returns:
            The version by key; the unreachable are left out.
        """


class RecordFiles(ABC):
    """The folder a record is built in, with the file that remembers which record it is."""

    @abstractmethod
    def is_directory(self, path: Path) -> bool:
        """Whether there is a folder.

        Args:
            path: The path.

        Returns:
            True when so.
        """

    @abstractmethod
    def is_file(self, path: Path) -> bool:
        """Whether there is a file.

        Args:
            path: The path.

        Returns:
            True when so.
        """

    @abstractmethod
    def read_record(self, output_dir: Path, name: str) -> Document | None:
        """Reads the file of a record.

        Args:
            output_dir: The folder.
            name: The file.

        Returns:
            It, or None if not there.
        """

    @abstractmethod
    def write_record(self, output_dir: Path, name: str, record: Document) -> None:
        """Writes the file of a record.

        Args:
            output_dir: The folder.
            name: The file.
            record: The record.
        """

    @abstractmethod
    def files(self, directory: Path) -> list[Path]:
        """The files at the top of a folder.

        Args:
            directory: The folder.

        Returns:
            Them, sorted.
        """

    @abstractmethod
    def size(self, path: Path) -> int:
        """The size of a file.

        Args:
            path: The file.

        Returns:
            Bytes.
        """

    @abstractmethod
    def md5(self, path: Path) -> str:
        """The MD5 of a file, which is how a repository says what it holds.

        Args:
            path: The file.

        Returns:
            It, in hexadecimal.
        """

    @abstractmethod
    def replace_text(self, path: Path, old: str, new: str) -> None:
        """Replaces a text in a file; nothing happens if there is none.

        Args:
            path: The file.
            old: What is there.
            new: What goes.
        """

    @abstractmethod
    def set_notes(self, citation_path: Path, notes: str) -> None:
        """Sets the notes of a CITATION.cff.

        Args:
            citation_path: The file.
            notes: The text.
        """

    @abstractmethod
    def copy_present(self, names: list[str], source_dir: Path, target_dir: Path) -> None:
        """Copies the files that are there.

        Args:
            names: Their names.
            source_dir: From.
            target_dir: To.
        """

    @abstractmethod
    def scratch_folder(self, prefix: str) -> AbstractContextManager[Path]:
        """A temporary folder.

        Args:
            prefix: How its name starts.

        Returns:
            A context that gives it and removes it on leaving.
        """


class ProductMetadataService(ABC):
    """The metadata.json of a product of any type, and the datapackage.json of a Camtrap DP."""

    @abstractmethod
    def product_types(self) -> list[str]:
        """The types that can be published.

        Returns:
            Their names.
        """

    @abstractmethod
    def generate(
        self, product_type: str, input_dir: Path, *, anonymize_coordinates: bool = False, coordinate_decimals: int = 2,
        randomize_media_ids: bool = False, media_id_domain: str = "localhost", work_dir: Path | None = None,
    ) -> Document:
        """Validates the raw product and writes metadata.json with what can be read from it, once, before publishing.

        The options change the product itself, so every later export has them. With ``work_dir`` (Camtrap DP) they change a copy,
        and the original is left as it was.

        Args:
            product_type: ``camtrapdp``, ``yolo`` or ``software``.
            input_dir: The product.
            anonymize_coordinates: Round the coordinates (Camtrap DP).
            coordinate_decimals: Decimals kept.
            randomize_media_ids: Replace the media ids that are not UUIDs (Camtrap DP).
            media_id_domain: What the new ids are derived from.
            work_dir: An empty folder to do everything in, on a copy; the metadata is written there, and later steps read that folder.

        Returns:
            The metadata; a field that could not be read is None or empty.

        Raises:
            InvalidProduct: the product does not validate.
            InvalidRequest: ``work_dir`` is not empty, or is inside the package.
        """

    @abstractmethod
    def completeness(self, product_type: str, input_dir: Path) -> list[Finding]:
        """How complete the description of a product is, at the levels required, recommended and advanced.

        Args:
            product_type: The type of the product.
            input_dir: The product.

        Returns:
            What each check found; none for a type without checks. Only the required level has to be met to publish.

        Raises:
            InvalidProduct: the product does not validate.
        """

    @abstractmethod
    def source_checks(self, product_type: str) -> list[Document]:
        """The checks the source step offers for a type of product; none for a type without them.

        Args:
            product_type: The type of the product.

        Returns:
            Each with its ``id``, ``label``, ``description``, ``unit`` and ``default``.
        """

    @abstractmethod
    def run_source_checks(self, product_type: str, input_dir: Path, checks: list[str]) -> list[Document]:
        """Runs some of the checks of ``source_checks`` over a product.

        Args:
            product_type: The type of the product.
            input_dir: The product.
            checks: The ids to run.

        Returns:
            One answer for each, as the checks of a YOLO dataset give.

        Raises:
            InvalidProduct: the product cannot be read.
        """

    @abstractmethod
    def publication_checks(self, input_dir: Path, *, public_urls: bool = False, check_urls: bool = False, sample: int = 20) -> list[Check]:
        """What a Camtrap DP must still fix before it is published: repeated identifiers, references to what does not exist, a missing
        license for the images, addresses that are not public or are signed, machine observations that do not say how sure they were.

        Args:
            input_dir: The package.
            public_urls: Whether every public media must already have a public http(s) address (it must for GBIF).
            check_urls: Whether to ask for a sample of those addresses (it goes to the network).
            sample: How many to ask for.

        Returns:
            What is wrong, errors first; none if all is well. Nothing is changed.

        Raises:
            InvalidProduct: it has no datapackage.json or one that is not JSON.
        """

    @abstractmethod
    def read(self, input_dir: Path) -> Document:
        """The metadata of a product.

        Args:
            input_dir: The product.

        Returns:
            metadata.json.

        Raises:
            NotPrepared: there is none.
            InvalidProduct: it is not valid.
        """

    @abstractmethod
    def update(self, input_dir: Path, updates: Document) -> Document:
        """Merges what the user supplies into metadata.json.

        Args:
            input_dir: The product.
            updates: The fields.

        Returns:
            The result.

        Raises:
            InvalidProduct: the result does not match its schema.
        """

    @abstractmethod
    def summary(self, input_dir: Path) -> Document:
        """The main fields of a product.

        Args:
            input_dir: The product.

        Returns:
            Them, with ``hfh_repo_id`` if the homepage is a dataset of Hugging Face.

        Raises:
            FileNotFoundError: there is no metadata.json.
        """

    @abstractmethod
    def read_datapackage_fields(self, input_dir: Path) -> Document:
        """The editable fields of datapackage.json, before there is a metadata.json.

        Args:
            input_dir: The product.

        Returns:
            Them.
        """

    @abstractmethod
    def update_datapackage(self, input_dir: Path, updates: Document) -> None:
        """Patches datapackage.json; before ``generate``, which reads it from there.

        Args:
            input_dir: The product.
            updates: The fields.
        """

    @abstractmethod
    def datapackage_path(self, input_dir: Path) -> Path:
        """Where datapackage.json is.

        Args:
            input_dir: The product.

        Returns:
            The file.

        Raises:
            FileNotFoundError: there is none.
        """

    @abstractmethod
    def open_folder(self, path: Path) -> None:
        """Opens a folder in the file manager; the app runs on the user's computer.

        Args:
            path: The folder.

        Raises:
            FileNotFoundError: it is not a folder.
        """


class YoloService(ABC):
    """A local YOLO dataset, which is never modified: only a session's working copy of its data.yaml is."""

    @abstractmethod
    def resolve_local_source(self, path: str, *, task_id: str | None = None) -> Document:
        """Makes or refreshes the working copy of a dataset.

        Args:
            path: The folder of the dataset, a zip file with it or the address of one.
            task_id: The session of an earlier attempt, or None.

        Returns:
            ``{"status", "workingDir", "sourceDir", "datasetDir", "taskId", "error"}``; ``datasetDir`` is where the images
            are: the folder given, or the one a zip was extracted into (None if it could not be).
        """

    @abstractmethod
    def read_data_yaml_fields(self, input_dir: Path) -> Document:
        """The editable keys of data.yaml, the classes, the images per split and warnings.

        Args:
            input_dir: The product.

        Returns:
            Them.

        Raises:
            InvalidProduct: the dataset cannot be read.
        """

    @abstractmethod
    def update_data_yaml(self, input_dir: Path, fields: Any) -> None:
        """Writes the edited keys in the working copy's data.yaml, before the metadata is generated.

        Args:
            input_dir: The product.
            fields: The keys.
        """

    @abstractmethod
    def remove_gps(self, input_dir: Path, remove: bool | None) -> bool:
        """Whether the GPS position is removed from the published images, changing it first if told.

        Args:
            input_dir: The product.
            remove: The new value; None leaves it as it is.

        Returns:
            The value.
        """

    @abstractmethod
    def structure_checks(self, input_dir: Path) -> Document:
        """Each structural requirement of a YOLO dataset.

        Args:
            input_dir: The product.

        Returns:
            ``{"checks", "ok"}``.
        """

    @abstractmethod
    def run_deep_checks(self, input_dir: Path, checks: list[str]) -> Document:
        """Checks every image, and keeps a report.

        Args:
            input_dir: The product.
            checks: The checks asked for.

        Returns:
            ``{"results", "report_id"}``.

        Raises:
            InvalidProduct: the dataset cannot be read.
        """


class ProductStore(ABC):
    """Products on disk."""

    @abstractmethod
    def product_types(self) -> list[str]:
        """See ``ProductMetadataService.product_types``."""

    @abstractmethod
    def generate_metadata(self, product_type: str, input_dir: Path, **options: Any) -> Document:
        """See ``ProductMetadataService.generate``.

        Args:
            product_type: ``camtrapdp``, ``yolo`` or ``software``.
            input_dir: The product.
            **options: The options of ``generate``.

        Returns:
            The metadata.
        """

    @abstractmethod
    def camtrapdp_tables(self, input_dir: Path) -> Document:
        """The descriptor and the three tables of a Camtrap DP, as they are on disk.

        Args:
            input_dir: The package.

        Returns:
            ``{"datapackage", "deployments", "media", "observations"}``: the JSON, and the rows of each table (none if it is missing).

        Raises:
            InvalidProduct: no datapackage.json, or it is not JSON.
        """

    @abstractmethod
    def source_checks(self, product_type: str) -> list[Document]:
        """See ``ProductAdapter.source_checks``."""

    @abstractmethod
    def run_source_checks(self, product_type: str, input_dir: Path, checks: list[str]) -> list[Document]:
        """See ``ProductAdapter.run_source_checks``."""

    @abstractmethod
    def completeness_data(self, product_type: str, input_dir: Path) -> Document:
        """What a product says of itself, for its completeness; see ``ProductAdapter.completeness_data``.

        Args:
            product_type: The type of the product.
            input_dir: The product.

        Returns:
            The data to check.
        """

    @abstractmethod
    def read_metadata(self, input_dir: Path) -> Document:
        """See ``ProductMetadataService.read``."""

    @abstractmethod
    def has_metadata(self, input_dir: Path) -> bool:
        """Whether there is a metadata.json.

        Args:
            input_dir: The product.

        Returns:
            True when there is.
        """

    @abstractmethod
    def update_metadata(self, input_dir: Path, updates: Document) -> Document:
        """See ``ProductMetadataService.update``."""

    @abstractmethod
    def read_datapackage(self, input_dir: Path) -> Document:
        """Reads datapackage.json.

        Args:
            input_dir: The product.

        Returns:
            Its content; empty if there is none that can be read.
        """

    @abstractmethod
    def update_datapackage(self, input_dir: Path, updates: Document) -> None:
        """See ``ProductMetadataService.update_datapackage``."""

    @abstractmethod
    def datapackage_path(self, input_dir: Path) -> Path:
        """See ``ProductMetadataService.datapackage_path``."""


class MediaProbe(ABC):
    """Asks a public address what it serves."""

    @abstractmethod
    def head(self, address: str) -> tuple[int | None, str | None]:
        """What an address answers to a request for its headers.

        Args:
            address: A http(s) address.

        Returns:
            The status, and the ``Content-Type``; the status is None if it could not be reached.
        """


class Desktop(ABC):
    """The desktop of the user."""
    @abstractmethod
    def open_folder(self, path: Path) -> None:
        """See ``ProductMetadataService.open_folder``."""


class YoloDatasets(ABC):
    """YOLO datasets on disk. Its methods raise ``InvalidProduct`` on one that cannot be read."""

    @abstractmethod
    def ndjson_in(self, folder: Path) -> Path | None:
        """The NDJSON file a folder stands for: the folder has no data.yaml and holds one NDJSON file at its root.

        Args:
            folder: What was given.

        Returns:
            The file; None if the folder is a dataset as it is, or has none.

        Raises:
            InvalidProduct: it has several, so that there is no telling which.
        """

    @abstractmethod
    def extract_source(self, source: str, target: Path) -> Path:
        """Extracts a dataset that comes in a zip.

        Args:
            source: The zip file, or its address.
            target: The folder to extract into; what it had is replaced.

        Returns:
            The folder of the dataset.

        Raises:
            InvalidProduct: it is not a zip of a dataset.
            SourceError: it cannot be downloaded.
            NotEnoughSpace: it does not fit.
        """

    @abstractmethod
    def create_working_copy(self, source: Path, target: Path) -> Path:
        """Copies what may be edited, leaving the source untouched.

        Args:
            source: The dataset.
            target: The copy.

        Returns:
            The copy.
        """

    @abstractmethod
    def check(self, dataset: Path) -> list[str]:
        """Validates a dataset.

        Args:
            dataset: The folder of the dataset.

        Returns:
            The warnings of a valid one.
        """

    @abstractmethod
    def class_names(self, dataset: Path) -> Any:
        """The classes data.yaml names.

        Args:
            dataset: The folder of the dataset.

        Returns:
            Them.
        """

    @abstractmethod
    def split_image_counts(self, dataset: Path) -> Document:
        """How many images each split has.

        Args:
            dataset: The folder of the dataset.

        Returns:
            The number by split.
        """

    @abstractmethod
    def read_fields(self, dataset: Path) -> Document:
        """The editable keys of data.yaml.

        Args:
            dataset: The folder of the dataset.

        Returns:
            Them.
        """

    @abstractmethod
    def update_fields(self, dataset: Path, fields: Any) -> None:
        """Writes those keys.

        Args:
            dataset: The folder of the dataset.
            fields: The keys.
        """

    @abstractmethod
    def removes_gps(self, dataset: Path) -> bool:
        """Whether the GPS position is removed from the published images.

        Args:
            dataset: The folder of the dataset.

        Returns:
            True when so.
        """

    @abstractmethod
    def set_remove_gps(self, dataset: Path, remove: bool) -> None:
        """Changes that.

        Args:
            dataset: The folder of the dataset.
            remove: Whether the position is removed.
        """

    @abstractmethod
    def structure_checks(self, dataset: Path) -> list[Document]:
        """Each structural requirement and whether it holds.

        Args:
            dataset: The folder of the dataset.

        Returns:
            One record per check.
        """

    @abstractmethod
    def deep_checks(self, dataset: Path, checks: list[str]) -> list[Document]:
        """The checks asked for, over every image.

        Args:
            dataset: The folder of the dataset.
            checks: Their names.

        Returns:
            One record per check.
        """

    @abstractmethod
    def root(self, dataset: Path) -> Path:
        """Where the images and labels of a working copy really are.

        Args:
            dataset: The folder of the dataset.

        Returns:
            The folder.
        """


class ProductAdapter(ABC):
    """What is particular to a type of product, one implementation per type.

    All paths are folders on disk and all methods are synchronous.

    Attributes:
        product_type: The type.
        always_mirror: Whether mirror and link cannot mean anything different: a YOLO's images are plain local files, with no
            external place a link could point to.
    """

    product_type: str
    # True when Mirror and Link can't mean anything different for this
    # product (YOLO: its images are plain local files, with no external
    # host a Link-mode export could point at instead) — every repo's
    # prepare/upload then always behaves as Mirror, whatever was asked for.
    always_mirror: bool

    @abstractmethod
    def validate(self, input_dir: Path) -> None:
        """Checks that a folder is a product of this type.

        Args:
            input_dir: The product.

        Raises:
            InvalidProduct: it is not.
        """

    @abstractmethod
    def extract_metadata(self, input_dir: Path) -> Document:
        """Reads the metadata of the product, once, right after it is obtained.

        Args:
            input_dir: The product.

        Returns:
            ``title``, ``description``, ``version``, ``license`` (``id``, ``name``, ``url``), ``authors`` (``name``, ``affiliation``) and ``homepage``.

        Raises:
            InvalidProduct: a required field cannot be determined.
        """

    @abstractmethod
    def checkout_release(self, input_dir: Path, *, version: Optional[str]) -> Optional[str]:
        """Moves a source that is a git checkout to the tag of its version, if there is one.

        So what is published matches the version metadata.json cites, not whatever the default branch was when cloned. Only a software
        application has anything to do here.

        Args:
            input_dir: The product.
            version: The version, or None.

        Returns:
            The tag checked out; None if there is nothing to do, no version or no matching tag. The web app warns when a version was given and none matched.

        Raises:
            SourceError: there is a matching tag but it can't be checked out.
        """

    @abstractmethod
    def prepare(
        self, input_dir: Path, output_dir: Path, *, mirror: bool, image_timeout: int,
        media_dir: Optional[Path] = None, media_cache_dir: Optional[Path] = None,
    ) -> None:
        """Copies or generates the product's own files into the folder of an export.

        Args:
            input_dir: The product.
            output_dir: The folder, already made.
            mirror: Whether the media go too.
            image_timeout: Seconds to wait for one image.
            media_dir: Where media referenced by relative path are read, when ``input_dir`` is only a copy of the core files (Camtrap DP).
            media_cache_dir: Shared by the repositories of a run, so that each file is got once and then linked (Camtrap DP).
        """

    def working_copy(self, input_dir: Path, work_dir: Path) -> Path:
        """A copy of the product to transform, so that the original is never changed.

        Only a Camtrap DP is transformed before it is published; any other product is returned as it is.

        Args:
            input_dir: The product.
            work_dir: An empty folder for the copy.

        Returns:
            Where to go on from: ``work_dir``, or ``input_dir`` if there is nothing to transform.

        Raises:
            InvalidRequest: ``work_dir`` is not empty, or is inside the product.
        """
        return input_dir

    @abstractmethod
    def anonymize_coordinates(self, input_dir: Path, *, decimals: int) -> None:
        """Rounds the coordinates of the product in place; only a Camtrap DP has any.

        Args:
            input_dir: The product.
            decimals: Decimals kept.
        """

    @abstractmethod
    def randomize_media_ids(self, input_dir: Path, *, domain: str = "localhost") -> None:
        """Replaces in place the media ids that are not UUIDs with ones derived from a domain.

        So published ids do not tell how the source numbered them, and do not collide with another source's. Only a Camtrap DP has
        media ids.

        Args:
            input_dir: The product.
            domain: What they are derived from.
        """

    @abstractmethod
    def extract_core_files(self, output_dir: Path, target_dir: Path) -> None:
        """Takes the product's own files out of a prepared export, without what the repository added.

        The next repository in the order gets a clean copy, with the changes of this one, such as private media removed.

        Args:
            output_dir: The folder of the export.
            target_dir: To.
        """

    @abstractmethod
    def link_media_to_hfh(self, output_dir: Path, hfh_repo_id: str) -> int:
        """Rewrites where the media are to the addresses of a dataset of Hugging Face.

        Args:
            output_dir: The folder of the export.
            hfh_repo_id: The dataset.

        Returns:
            How many changed; 0 for a type with nothing to rewrite.
        """

    @abstractmethod
    def bundle_local_zip(self, input_dir: Path, output_dir: Path, zip_path: Path, *, embed_images: bool) -> None:
        """Writes one self-contained zip of the product, for repositories that do not hold folders.

        A software application zips its original files under their own names; the others zip the export.

        Args:
            input_dir: The product before this repository prepared it.
            output_dir: The folder of the export.
            zip_path: The zip.
            embed_images: Whether the images go inside.
        """

    def completeness_data(self, input_dir: Path) -> Document:
        """What the product says of itself, for ``completeness.check_completeness``.

        Args:
            input_dir: The product, with its metadata.json if it has been generated.

        Returns:
            By default what ``extract_metadata`` reads; a type whose description is in other files adds them.
        """
        return self.extract_metadata(input_dir)

    def source_checks(self) -> list[Document]:
        """The checks that the source step of the web app offers for this type, each one over the whole product.

        Returns:
            For each: ``id``, ``label``, ``description``, ``unit`` (``one`` and ``many``, what its failures are counted in) and
            ``default`` (``skip``, ``warn`` or ``must``); none by default.
        """
        return []

    def run_source_checks(self, input_dir: Path, checks: list[str]) -> list[Document]:
        """Runs some of the checks of ``source_checks``.

        Args:
            input_dir: The product.
            checks: The ids to run.

        Returns:
            One answer for each: ``check``, ``label``, ``ok``, ``message``, ``total``, ``failures`` (the first of them),
            ``truncated`` and ``failure_message``.
        """
        return []

    def record_summary(self, output_dir: Path) -> str:
        """What the page of a record says of the product beyond its description, as HTML: its classes, its files, how to cite.

        Args:
            output_dir: The folder of the export, already prepared.

        Returns:
            The HTML; empty by default.
        """
        return ""

    def write_documentation(self, output_dir: Path, folder: str = "") -> list[str]:
        """Writes the documents of this type that go beside the README of a record, besides the README itself.

        Args:
            output_dir: The folder of the export.
            folder: A subfolder of the export for them; none to leave them beside the README.

        Returns:
            The names of the files written; none by default.
        """
        return []

    @abstractmethod
    def readme_context(self, output_dir: Path) -> Document:
        """What the README of this type needs beyond the common values.

        Args:
            output_dir: The folder of the export.

        Returns:
            The values; empty for none.
        """


class ModelService(ABC):
    """A local AI model, which is never modified: a session's working copy holds its model.yaml and links to its files."""

    @abstractmethod
    def resolve_source(self, path: str, *, task_id: str | None = None) -> Document:
        """Makes or refreshes the working copy of a model.

        Args:
            path: The folder of the model, a zip file with it or the address of one.
            task_id: The session of an earlier attempt, or None.

        Returns:
            ``{"status", "workingDir", "sourceDir", "datasetDir", "taskId", "error"}``; a model that is not valid is told in
            ``error``.
        """

    @abstractmethod
    def read_card(self, input_dir: Path) -> Document:
        """What the editor shows.

        Args:
            input_dir: The working copy.

        Returns:
            ``{"card", "weights"}``: what model.yaml says, and the name and size of each file of weights.

        Raises:
            InvalidProduct: model.yaml cannot be read.
        """

    @abstractmethod
    def update_card(self, input_dir: Path, card: Any) -> None:
        """Writes model.yaml in the working copy.

        Args:
            input_dir: The working copy.
            card: What it is to say.
        """


class ModelFolders(ABC):
    """AI models on disk. Its methods raise ``InvalidProduct`` on one that cannot be read."""

    @abstractmethod
    def extract_source(self, source: str, target: Path) -> Path:
        """Extracts a model that comes in a zip.

        Args:
            source: The zip file, or its address.
            target: The folder to extract into; what it had is replaced.

        Returns:
            The folder of the model.

        Raises:
            InvalidProduct: it is not a zip of a model.
            SourceError: it cannot be downloaded.
            NotEnoughSpace: it does not fit.
        """

    @abstractmethod
    def create_working_copy(self, source: Path, target: Path) -> Path:
        """A folder with its own model.yaml, empty if the model has none, and links to the weights and the extra files.

        Args:
            source: The folder of the model.
            target: The folder to make; what it had is replaced.

        Returns:
            It.

        Raises:
            InvalidProduct: the model has no weights, or its model.yaml is not valid.
        """

    @abstractmethod
    def read_card(self, directory: Path) -> Document:
        """What model.yaml says.

        Args:
            directory: The folder of the model.

        Returns:
            Its keys.
        """

    @abstractmethod
    def write_card(self, directory: Path, card: Any) -> None:
        """Writes model.yaml, without the keys left empty.

        Args:
            directory: The folder of the model.
            card: What it is to say.
        """

    @abstractmethod
    def weights(self, directory: Path) -> list[Document]:
        """The files of weights.

        Args:
            directory: The folder of the model.

        Returns:
            ``{"name", "size"}`` of each.
        """


class GalleryService(ABC):
    """A local image gallery, which is never modified: a session's working copy holds its gallery.yaml and links to its images."""

    @abstractmethod
    def resolve_source(self, path: str, *, task_id: str | None = None) -> Document:
        """Makes or refreshes the working copy of a gallery.

        Args:
            path: The folder of the images, a zip file with them or the address of one.
            task_id: The session of an earlier attempt, or None.

        Returns:
            ``{"status", "workingDir", "sourceDir", "datasetDir", "taskId", "error"}``; a source that is not valid is told in
            ``error``.
        """

    @abstractmethod
    def read_card(self, input_dir: Path) -> Document:
        """What the editor shows.

        Args:
            input_dir: The working copy.

        Returns:
            ``{"card", "images"}``: what gallery.yaml says, and how many images there are, their size and how many say where they were taken.

        Raises:
            InvalidProduct: gallery.yaml cannot be read.
        """

    @abstractmethod
    def update_card(self, input_dir: Path, card: Any) -> None:
        """Writes gallery.yaml in the working copy.

        Args:
            input_dir: The working copy.
            card: What it is to say.
        """

    @abstractmethod
    def read_catalog(self, input_dir: Path) -> Document:
        """The catalog.csv of the working copy, for the editor.

        Args:
            input_dir: The working copy.

        Returns:
            ``{"known", "rows", "images"}``: the columns an author may use with what each is, the rows there are (none without a
            catalog) and the path of each image under ``images/``.

        Raises:
            InvalidProduct: the catalog is not valid.
        """

    @abstractmethod
    def update_catalog(self, input_dir: Path, rows: list[dict[str, str]]) -> None:
        """Writes catalog.csv in the working copy; with no row that says anything, there is none.

        Args:
            input_dir: The working copy.
            rows: One per image, with its ``filename`` and the columns it has.

        Raises:
            InvalidProduct: what the rows say is not valid (a date that is not ISO 8601, a latitude out of range, a file named twice).
        """


class GalleryFolders(ABC):
    """Image galleries on disk. Its methods raise ``InvalidProduct`` on one that cannot be read."""

    @abstractmethod
    def extract_source(self, source: str, target: Path) -> Path:
        """Extracts a gallery that comes in a zip.

        Args:
            source: The zip file, or its address.
            target: The folder to extract into; what it had is replaced.

        Returns:
            The folder of the gallery.

        Raises:
            InvalidProduct: it is not a zip with images.
            SourceError: it cannot be downloaded.
            NotEnoughSpace: it does not fit.
        """

    @abstractmethod
    def create_working_copy(self, source: Path, target: Path) -> Path:
        """A folder with its own gallery.yaml, empty if the source has none, and links to the images under ``images/``.

        Args:
            source: The folder of the gallery.
            target: The folder to make; what it had is replaced.

        Returns:
            It.

        Raises:
            InvalidProduct: there are no images, or its gallery.yaml is not valid.
        """

    @abstractmethod
    def read_card(self, directory: Path) -> Document:
        """What gallery.yaml says.

        Args:
            directory: The folder of the gallery.

        Returns:
            Its keys.
        """

    @abstractmethod
    def write_card(self, directory: Path, card: Any) -> None:
        """Writes gallery.yaml, without the keys left empty.

        Args:
            directory: The folder of the gallery.
            card: What it is to say.
        """

    @abstractmethod
    def read_catalog(self, directory: Path) -> Document:
        """The catalog.csv of the folder, and the images it can describe.

        Args:
            directory: The folder of the gallery.

        Returns:
            ``known``, ``rows`` and ``images``, as ``GalleryService.read_catalog``.

        Raises:
            InvalidProduct: the catalog is not valid.
        """

    @abstractmethod
    def write_catalog(self, directory: Path, rows: list[dict[str, str]]) -> None:
        """Writes catalog.csv, or removes it if no row says anything.

        Args:
            directory: The folder of the gallery.
            rows: One per image.

        Raises:
            InvalidProduct: what the rows say is not valid.
        """

    @abstractmethod
    def summary(self, directory: Path) -> dict[str, int]:
        """The images in numbers.

        Args:
            directory: The folder of the gallery.

        Returns:
            ``count``, ``size`` in bytes and ``with_gps``.
        """


class SoftwareFolders(ABC):
    """What a software application's folders do with a source that is not a git address: a folder or a zip."""

    @abstractmethod
    def extract_source(self, source: str, target: Path) -> Path:
        """Extracts a zip, replacing what an earlier attempt left.

        Args:
            source: The zip file, or its address.
            target: The folder to extract into.

        Returns:
            The folder of the application: the root of the zip or the only folder it holds, the one with ``CITATION.cff``.

        Raises:
            InvalidProduct: it is not a zip, or it holds no ``CITATION.cff``.
        """

    @abstractmethod
    def create_working_copy(self, source: Path, target: Path) -> Path:
        """Makes the session's own copy of the application, which the app may write to (``metadata.json``) and move to a tag.

        Args:
            source: The folder of the application.
            target: The folder to make; what it had is replaced.

        Returns:
            ``target``.

        Raises:
            InvalidProduct: the folder has no ``CITATION.cff``.
        """


class SoftwareService(ABC):
    """A software application given as a folder, a zip or the address of a zip, which is never modified: the session holds a copy."""

    @abstractmethod
    def resolve_source(self, path: str, *, task_id: str | None = None) -> Document:
        """Makes or refreshes the working copy of an application.

        Args:
            path: A folder, a zip file or the address of a zip.
            task_id: The session of an earlier attempt, or None.

        Returns:
            ``{"status", "workingDir", "sourceDir", "datasetDir", "taskId", "error"}``; a source that is not valid is told in
            ``error``.
        """
