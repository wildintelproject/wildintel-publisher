"""The contract of the publication on Zenodo, and what it needs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, Optional, Protocol

from wildintel_publisher.modules.products.domain.ports import CitationTexts


class RecordLimits(CitationTexts, Protocol):
    """The limits of a record, from the settings (None: not limited)."""

    max_record_size_gb: float | None
    max_files: int | None
    max_file_size_gb: float | None


class ZenodoService(ABC):
    @abstractmethod
    def connection_defaults(self) -> dict:
        """The defaults of the settings; of the token, only whether it is there."""

    @abstractmethod
    def resolve_token(self, token: str | None, environment: str | None = None) -> str:
        """The given one, else ZENODO_TOKEN, else the saved one. Raises ValueError if there is none."""

    @abstractmethod
    def save_config(self, environment: str | None, communities: str | None, token: str | None) -> None: ...

    @abstractmethod
    def test_token(self, token: str, environment: str) -> dict:
        """{"ok": True}. Raises ValueError if Zenodo rejects it, RuntimeError on any other error."""

    @abstractmethod
    def search_depositions(self, environment: str, token: str, query: str | None = None) -> list[dict]:
        """The token's published depositions (the latest version of each): {"id", "title", "version", "published"}."""

    @abstractmethod
    def download_files(self, *, environment: str, deposition_id: int, token: str, target_dir: Path) -> Path: ...

    @abstractmethod
    def prepare(
        self, *, input_dir: Path, output_dir: Path, metadata: RecordLimits, hfh_repo_id: Optional[str] = None,
        self_contained: Optional[bool] = None, version: str = "1.0", image_timeout: int = 60, overwrite: bool = False,
        fit_archive_size: bool = True, max_zip_bytes: Optional[int] = None, min_image_edge: int = 640,
        media_dir: Optional[Path] = None, media_cache_dir: Optional[Path] = None,
    ) -> Path:
        """Builds the record of the product in `input_dir`."""

    @abstractmethod
    def write_readme(
        self, export_dir: Path, version: str, product_type: str, *, title: str, description: str, license_id: str,
        authors: list, date_released: str, hfh_repo_id: Optional[str], homepage: Optional[str] = None,
        self_contained: bool, publisher: Optional[dict] = None, copyright_holders: Optional[list[str]] = None,
    ) -> Path: ...

    @abstractmethod
    def upload(
        self, output_dir: Path, *, token: str, environment: str, communities: Optional[str], hfh_repo_id: Optional[str],
        existing_deposition_id: Optional[str] = None,
    ) -> dict:
        """Creates or reuses the deposition and uploads the record, without publishing; returns the local record."""

    @abstractmethod
    def release(self, output_dir: Path, *, token: str) -> dict:
        """Publishes the deposition of `output_dir` and writes its DOI in the citation."""

    @abstractmethod
    def record_environment(self, output_dir: Path) -> str:
        """The environment the record was uploaded to: what its token is picked by."""

    @abstractmethod
    def cite_doi(self, citation_path: Path, *, doi: str, record_url: str, environment: str) -> None:
        """Writes a Zenodo DOI in a CITATION.cff; a sandbox one only as a test identifier."""

    @abstractmethod
    def sync_doi(self, *, zenodo_output_dir: Path, hfh_output_dir: Path) -> str:
        """Writes the published DOI in the HuggingFace Hub export, locally."""

    @abstractmethod
    def publish_doi_to_hfh(self, *, environment: str, deposition_id: int, token: str, hfh_repo_id: str, hfh_token: str) -> dict:
        """Writes the published DOI in a dataset on the Hub itself: {"doi", "repo_url"}."""

    @abstractmethod
    def copy_prepared_output(self, *, output_dir: Path, target_dir: Path) -> Path:
        """The product's own files with the changes of the publication, and zenodo_record.json."""

    @abstractmethod
    def start_publish(
        self, *, input_dir: Path, output_dir: Path, version: str, timeout: int, mirror_images: bool,
        hfh_repo_id: str | None, environment: str, communities: str | None, token: str, output_mode: str = "prepared",
    ) -> str:
        """prepare, upload and release in the background (needs a running event loop); returns the task's id."""

    @abstractmethod
    def publish_status(self, task_id: str) -> dict[str, Any] | None: ...


class ZenodoApi(ABC):
    """Zenodo's API; the token goes in a header, never in the address. Methods raise RuntimeError on an error answer."""

    @abstractmethod
    def token_status(self, environment: str, token: str) -> int: ...

    @abstractmethod
    def create(self, environment: str, token: str) -> dict: ...

    @abstractmethod
    def get(self, environment: str, token: str, deposition_id) -> dict: ...

    @abstractmethod
    def update_metadata(self, environment: str, token: str, deposition_id, metadata: dict) -> dict: ...

    @abstractmethod
    def upload_file(self, bucket_url: str, token: str, path: Path) -> None: ...

    @abstractmethod
    def set_default_preview(
        self, environment: str, token: str, deposition_id, filename: str | None, copyright_text: str | None = None,
    ) -> None: ...

    @abstractmethod
    def publish(self, environment: str, token: str, deposition_id) -> None: ...

    @abstractmethod
    def new_version(self, environment: str, token: str, deposition_id) -> dict:
        """The draft of a new version, linked to the published one."""

    @abstractmethod
    def delete_file(self, environment: str, token: str, deposition_id, file_id: str) -> None: ...

    @abstractmethod
    def published(self, environment: str, token: str, query: str | None) -> list[dict]: ...

    @abstractmethod
    def download_files(self, token: str, deposition: dict, target_dir: Path) -> None: ...


class RecordFiles(ABC):
    @abstractmethod
    def is_directory(self, path: Path) -> bool: ...

    @abstractmethod
    def is_file(self, path: Path) -> bool: ...

    @abstractmethod
    def read_record(self, output_dir: Path, name: str) -> Optional[dict]: ...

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


class ZenodoConfig(ABC):
    @abstractmethod
    def environment(self) -> str: ...

    @abstractmethod
    def value(self, field: str, environment: str | None = None) -> str | None:
        """The saved token or communities of an environment."""

    @abstractmethod
    def environment_token(self) -> str | None: ...

    @abstractmethod
    def output_dir(self) -> Path: ...

    @abstractmethod
    def limits(self) -> RecordLimits: ...

    @abstractmethod
    def save(self, environment: str | None, communities: str | None, token: str | None) -> None: ...
