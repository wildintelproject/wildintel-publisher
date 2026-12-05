"""The contract of the publication on Hugging Face Hub, and what it needs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, Callable, Optional, TypeVar

from wildintel_publisher.modules.products.domain.ports import CitationTexts

_T = TypeVar("_T")


class HFHService(ABC):
    @abstractmethod
    def connection_defaults(self) -> dict:
        """The defaults of the settings; of the token, only whether it is there."""

    @abstractmethod
    def resolve_token(self, token: str | None) -> str:
        """The given one, else HF_TOKEN, else the saved one. Raises ValueError if there is none."""

    @abstractmethod
    def save_config(self, repo_id: str | None, token: str | None) -> None:
        """Saves the token and the user or organization of `repo_id` (the dataset's name is each product's)."""

    @abstractmethod
    def test_token(self, token: str, repo_id: str | None = None, version: str | None = None) -> dict:
        """{"ok", "username", "version_conflict"}; the Hub's own errors pass through."""

    @abstractmethod
    def repo_exists(self, repo_id: str, token: str | None) -> bool: ...

    @abstractmethod
    def list_my_datasets(self, token: str) -> list[dict]:
        """The datasets of the token's user and organizations: {"id", "title", "version", "published"}."""

    @abstractmethod
    def tag_exists(self, repo_id: str, tag: str, token: str) -> bool:
        """False too if the repository does not exist."""

    @abstractmethod
    def prepare(
        self, *, input_dir: Path, output_dir: Path, metadata: CitationTexts, version: str = "1.0", image_timeout: int = 60,
        overwrite: bool = False, mirror_images: bool = True, media_dir: Optional[Path] = None,
        media_cache_dir: Optional[Path] = None,
    ) -> Path:
        """Builds the export of the product in `input_dir`: its files, README.md, CITATION.cff, LICENSE and checksums."""

    @abstractmethod
    def write_readme(
        self, export_dir: Path, metadata: CitationTexts, version: str, product_type: str, *, title: str, description: str,
        license_id: str, authors: list, date_released: str, mirror_images: bool = True, publisher: dict | None = None,
        copyright_holders: list[str] | None = None,
    ) -> Path:
        """The dataset card of an export."""

    @abstractmethod
    def upload(self, output_dir: Path, *, repo_id: str, token: str, private: bool = True, mirror_images: bool = True) -> str:
        """Uploads the export, without tagging it yet; returns the repository's URL."""

    @abstractmethod
    def tag_release(self, *, repo_id: str, token: str, version: str) -> str:
        """Tags what was uploaded: from then on that version is closed."""

    @abstractmethod
    def release(self, *, repo_id: str, token: str, dry_run: bool = False, verify_only: bool = False) -> bool:
        """Makes the repository public and checks, without a token, that it is."""

    @abstractmethod
    def copy_prepared_output(self, *, output_dir: Path, target_dir: Path) -> Path:
        """The product's own files with the changes of the publication, CITATION.cff, README.md and checksums."""

    @abstractmethod
    def download_repo(self, *, repo_id: str, token: str, target_dir: Path) -> Path: ...

    @abstractmethod
    def sync_in_repo(self, *, repo_id: str, token: str, commit_message: str, edit: Callable[[Path], Optional[_T]]) -> Optional[_T]:
        """Edits the citation of a published dataset in place on the Hub."""

    @abstractmethod
    def start_publish(
        self, *, input_dir: Path, output_dir: Path | None, version: str, timeout: int, repo_id: str, private: bool, token: str,
        mirror_images: bool = True, output_mode: str = "prepared",
    ) -> str:
        """prepare, upload, tag and release in the background (needs a running event loop); returns the task's id."""

    @abstractmethod
    def publish_status(self, task_id: str) -> dict[str, Any] | None: ...


class Hub(ABC):
    """Hugging Face Hub, datasets only."""

    @abstractmethod
    def whoami(self, token: str) -> dict: ...

    @abstractmethod
    def repo_exists(self, repo_id: str, token: str | None) -> bool: ...

    @abstractmethod
    def create_repo(self, repo_id: str, token: str, *, private: bool) -> None: ...

    @abstractmethod
    def tags(self, repo_id: str, token: str | None) -> list[str]:
        """Empty if the repository does not exist."""

    @abstractmethod
    def datasets_of(self, token: str, owners: list[str]) -> list[dict]:
        """{"id", "title", "version tags", "published"} of every dataset of those owners."""

    @abstractmethod
    def upload_export(self, folder: Path, repo_id: str, token: str, *, message: str, ignore: list[str]) -> None:
        """One commit after which the repository holds exactly this folder."""

    @abstractmethod
    def create_tag(self, repo_id: str, tag: str, token: str) -> None:
        """Raises RuntimeError, saying so when the tag is already there."""

    @abstractmethod
    def is_private(self, repo_id: str, token: str) -> bool: ...

    @abstractmethod
    def make_public(self, repo_id: str, token: str) -> None: ...

    @abstractmethod
    def is_reachable(self, url: str) -> bool:
        """Without a token."""

    @abstractmethod
    def snapshot(self, repo_id: str, token: str, target_dir: Path) -> None: ...

    @abstractmethod
    def download_file(self, repo_id: str, token: str, name: str, folder: Path) -> None:
        """Does nothing if the repository has no such file."""

    @abstractmethod
    def upload_file(self, repo_id: str, token: str, name: str, path: Path, message: str) -> None: ...


class ExportFiles(ABC):
    """The files of an export that are Hugging Face Hub's own business."""

    @abstractmethod
    def is_directory(self, path: Path) -> bool: ...

    @abstractmethod
    def is_file(self, path: Path) -> bool: ...

    @abstractmethod
    def set_repo_id_in_readme(self, readme: Path, placeholder: str, repo_id: str) -> None: ...

    @abstractmethod
    def set_url_in_citation(self, citation: Path, url: str) -> None: ...

    @abstractmethod
    def write_record(self, output_dir: Path, name: str, record: dict) -> None: ...

    @abstractmethod
    def copy_present(self, names: list[str], source_dir: Path, target_dir: Path) -> None: ...

    @abstractmethod
    def lines(self, path: Path) -> list[str] | None:
        """None if there is no such file."""

    @abstractmethod
    def write_lines(self, path: Path, lines: list[str]) -> None: ...

    @abstractmethod
    def delete(self, path: Path) -> None: ...

    @abstractmethod
    def scratch_folder(self, prefix: str) -> AbstractContextManager[Path]:
        """A folder that is removed afterwards."""


class HFHConfig(ABC):
    @abstractmethod
    def username(self) -> str | None: ...

    @abstractmethod
    def saved_token(self) -> str | None: ...

    @abstractmethod
    def environment_token(self) -> str | None: ...

    @abstractmethod
    def output_dir(self) -> Path: ...

    @abstractmethod
    def citation_texts(self) -> CitationTexts: ...

    @abstractmethod
    def save(self, username: str | None, token: str | None) -> None: ...
