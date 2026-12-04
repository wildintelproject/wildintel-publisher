"""The contract of the publication on B2SHARE, and what it needs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any, Optional, Protocol

from wildintel_publisher.modules.products.domain.ports import CitationTexts


class RecordLimits(CitationTexts, Protocol):
    """The limits of a record, from the settings (None: not limited)."""

    max_record_size_gb: float | None
    max_files: int | None
    max_file_size_gb: float | None


class B2ShareService(ABC):
    @abstractmethod
    def connection_defaults(self) -> dict:
        """The defaults of the settings; of the token, only whether it is there."""

    @abstractmethod
    def resolve_token(self, token: str | None, environment: str | None = None) -> str:
        """The given one, else B2SHARE_TOKEN, else the saved one. Raises ValueError if there is none."""

    @abstractmethod
    def save_config(self, environment: str | None, community_id: str | None, token: str | None) -> None: ...

    @abstractmethod
    def test_token(self, token: str, environment: str) -> dict:
        """{"ok": True}. Raises ValueError if B2SHARE rejects it, RuntimeError on any other error."""

    @abstractmethod
    def search_records(self, environment: str, token: str, query: str | None = None) -> list[dict]:
        """The token's published records (the latest version of each): {"id", "title", "version", "published"}."""

    @abstractmethod
    def download_draft_files(self, *, environment: str, record_id: str, token: str, target_dir: Path) -> Path: ...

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
        self, export_dir: Path, version: str, product_type: str, *, self_contained: bool, title: str, description: str,
        license_id: str, authors: list, date_released: str, hfh_repo_id: Optional[str], homepage: Optional[str] = None,
        publisher: Optional[dict] = None, copyright_holders: Optional[list[str]] = None,
    ) -> Path: ...

    @abstractmethod
    def upload(
        self, output_dir: Path, *, token: str, environment: str, community_id: str, hfh_repo_id: Optional[str],
        existing_record_id: Optional[str] = None,
    ) -> dict:
        """Creates or reuses the draft and uploads the record, without publishing; returns the local record."""

    @abstractmethod
    def release(self, output_dir: Path, *, token: str) -> dict:
        """Submits the draft of `output_dir` for the community's review and writes its PID, if there is one already."""

    @abstractmethod
    def record_environment(self, output_dir: Path) -> str:
        """The environment the record was uploaded to: what its token is picked by."""

    @abstractmethod
    def cite_pid(self, citation_path: Path, *, pid: str, pid_kind: Optional[str], record_url: Optional[str]) -> None:
        """Writes a B2SHARE DOI or PID in a CITATION.cff."""

    @abstractmethod
    def sync_pid(self, *, b2share_output_dir: Path, hfh_output_dir: Path) -> Optional[str]:
        """Writes the PID in the HuggingFace Hub export, locally; None if there is none yet."""

    @abstractmethod
    def publish_pid_to_hfh(self, *, environment: str, record_id: str, token: str, hfh_repo_id: str, hfh_token: str) -> dict:
        """Writes the PID in a dataset on the Hub itself: {"pid", "repo_url"}."""

    @abstractmethod
    def copy_prepared_output(self, *, output_dir: Path, target_dir: Path) -> Path:
        """The product's own files with the changes of the publication, and b2share_record.json."""

    @abstractmethod
    def start_publish(
        self, *, input_dir: Path, output_dir: Path | None, version: str, timeout: int, mirror_images: bool,
        hfh_repo_id: str | None, environment: str, community_id: str, token: str, output_mode: str = "prepared",
    ) -> str:
        """prepare, upload and release in the background (needs a running event loop); returns the task's id."""

    @abstractmethod
    def publish_status(self, task_id: str) -> dict[str, Any] | None: ...


class B2ShareApi(ABC):
    """B2SHARE's API (InvenioRDM); the token goes in a header. Methods raise RuntimeError on an error answer."""

    @abstractmethod
    def token_status(self, environment: str, token: str) -> int: ...

    @abstractmethod
    def create_draft(self, environment: str, token: str, body: dict) -> dict: ...

    @abstractmethod
    def request_review(self, environment: str, token: str, record_id: str, community_id: str) -> None:
        """Which community the draft asks to join: B2SHARE always needs one."""

    @abstractmethod
    def reserve_doi(self, environment: str, token: str, record_id: str) -> Optional[str]: ...

    @abstractmethod
    def new_version(self, environment: str, token: str, record_id: str) -> dict:
        """The draft of a new version, linked to the published one; it has no files."""

    @abstractmethod
    def update_draft(self, environment: str, token: str, record_id: str, body: dict) -> dict: ...

    @abstractmethod
    def get(self, environment: str, token: str, record_id: str, draft: bool = False) -> dict: ...

    @abstractmethod
    def upload_file(self, environment: str, token: str, record_id: str, path: Path) -> None: ...

    @abstractmethod
    def submit_for_review(self, environment: str, token: str, record_id: str) -> None:
        """There is no publishing without the community's review."""

    @abstractmethod
    def published(self, environment: str, token: str, query: str | None) -> list[dict]: ...

    @abstractmethod
    def download_draft_files(self, environment: str, token: str, record_id: str, names: set[str], target_dir: Path) -> None: ...


class B2ShareConfig(ABC):
    @abstractmethod
    def environment(self) -> str: ...

    @abstractmethod
    def value(self, field: str, environment: str | None = None) -> str | None:
        """The saved token or community of an environment."""

    @abstractmethod
    def environment_token(self) -> str | None: ...

    @abstractmethod
    def output_dir(self) -> Path: ...

    @abstractmethod
    def limits(self) -> RecordLimits: ...

    @abstractmethod
    def save(self, environment: str | None, community_id: str | None, token: str | None) -> None: ...
