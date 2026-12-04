"""What products offers the other modules of its files."""
from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Callable


class PackageMedia(ABC):
    """The images of a Camtrap DP package."""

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
