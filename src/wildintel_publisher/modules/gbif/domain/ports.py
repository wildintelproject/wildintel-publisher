"""The contract of the GBIF registration, and what it needs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional

from wildintel_publisher.shared.environment import Environment


class GBIFService(ABC):
    @abstractmethod
    def connection_defaults(self) -> dict:
        """The defaults of the settings; of the credentials, only whether they are there."""

    @abstractmethod
    def resolve_credentials(self, username: str | None, password: str | None, environment: str | None = None) -> tuple[str, str]:
        """The given ones, else the environment variables, else the saved ones. Raises ValueError if one is missing."""

    @abstractmethod
    def save_config(
        self, environment: Environment | None, publishing_organization_key: str | None, installation_key: str | None,
        registry_language: str | None, username: str | None, password: str | None,
    ) -> None:
        """Saves what is given, under the environment given or configured."""

    @abstractmethod
    def test_credentials(self, username: str, password: str, environment: str) -> dict:
        """{"ok": True}. Raises ValueError if GBIF rejects them, RuntimeError on any other error."""

    @abstractmethod
    def list_installations(self) -> list[dict]:
        """The installations of the settings."""

    @abstractmethod
    def search_organization_datasets(self, organization_key: str, environment: str) -> list[dict]:
        """The datasets an organization has published (a public read): {"key", "title", "published"}."""

    @abstractmethod
    def validate_archive(self, url: str) -> dict:
        """{"ok": True} if `url` is a zip with a valid Camtrap DP whose media are all at public URLs; RuntimeError if
        not. Caught here, the failure would otherwise be GBIF's crawler giving up without saying anything."""

    @abstractmethod
    def register(
        self, archive_url: str, output_dir: Path, *, environment: str, publishing_organization_key: Optional[str],
        installation_key: Optional[str], username: Optional[str], password: Optional[str], title: str, description: str,
        license_url: str, registry_language: str, homepage: Optional[str] = None, dataset_key: Optional[str] = None,
        dry_run: bool = False,
    ) -> dict:
        """Registers or updates the dataset and points its endpoint at the archive."""

    @abstractmethod
    def sync_doi(self, *, gbif_output_dir: Path, hfh_output_dir: Path, checksums_path: Optional[Path] = None) -> str:
        """Writes the DOI of the registered dataset in the HuggingFace Hub export, locally; returns it."""

    @abstractmethod
    def publish_doi_to_hfh(
        self, *, gbif_output_dir: Path, hfh_output_dir: Path, hfh_repo_id: str, hfh_token: str,
        checksums_path: Path | None = None,
    ) -> dict:
        """`sync_doi` and upload of the changed files to the HuggingFace Hub dataset: {"doi", "repo_url"}."""


class GBIFRegistry(ABC):
    """GBIF's Registry API. Every method raises RuntimeError when GBIF answers with an error."""

    @abstractmethod
    def login_status(self, environment: str, username: str, password: str) -> int: ...

    @abstractmethod
    def published_datasets(self, environment: str, organization_key: str) -> list[dict]: ...

    @abstractmethod
    def create_dataset(self, environment: str, auth: tuple[str, str], payload: dict) -> str: ...

    @abstractmethod
    def update_dataset(self, environment: str, auth: tuple[str, str], key: str, payload: dict) -> None: ...

    @abstractmethod
    def replace_endpoint(self, environment: str, auth: tuple[str, str], key: str, endpoint_type: str, url: str) -> None:
        """Removes the endpoints of that type and adds this one, so that no stale one is left."""

    @abstractmethod
    def dataset(self, environment: str, auth: tuple[str, str], key: str) -> dict: ...


class GBIFRecords(ABC):
    @abstractmethod
    def read(self, output_dir: Path) -> Optional[dict]: ...

    @abstractmethod
    def write(self, output_dir: Path, record: dict) -> None: ...


class ArchiveInspector(ABC):
    @abstractmethod
    def media_paths(self, url: str) -> list[str]:
        """Downloads and validates the archive; returns the filePath of its media. Raises RuntimeError."""


class HubFiles(ABC):
    @abstractmethod
    def upload(self, *, repo_id: str, token: str, name: str, path: Path, message: str) -> None: ...


class GBIFConfig(ABC):
    @abstractmethod
    def environment(self) -> Environment: ...

    @abstractmethod
    def registry_language(self) -> str: ...

    @abstractmethod
    def output_dir(self) -> Path: ...

    @abstractmethod
    def value(self, field: str, environment: str | None = None) -> str | None:
        """The saved publishing_organization_key, installation_key, username or password of an environment."""

    @abstractmethod
    def environment_credentials(self) -> tuple[str | None, str | None]: ...

    @abstractmethod
    def installations(self) -> list[dict]: ...

    @abstractmethod
    def save(
        self, environment: Environment | None, publishing_organization_key: str | None, installation_key: str | None,
        registry_language: str | None, username: str | None, password: str | None,
    ) -> None: ...
