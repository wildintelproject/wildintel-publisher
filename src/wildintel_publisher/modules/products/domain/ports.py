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
