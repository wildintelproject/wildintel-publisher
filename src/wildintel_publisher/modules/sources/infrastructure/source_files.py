"""SourceFiles on disk."""
from __future__ import annotations

import hashlib
import shutil
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import httpx

from wildintel_publisher.modules.sources.domain.ports import SourceFiles
from wildintel_publisher.shared.archives import extract_all
from wildintel_publisher.shared.errors import InvalidProduct, SourceError


class DiskSourceFiles(SourceFiles):
    """``SourceFiles`` on disk."""
    def has_content(self, directory: Path) -> bool:
        """See ``SourceFiles.has_content``."""
        return directory.is_dir() and any(directory.iterdir())

    def is_directory(self, path: Path) -> bool:
        """See ``SourceFiles.is_directory``."""
        return path.is_dir()

    def remove(self, directory: Path) -> None:
        """See ``SourceFiles.remove``."""
        if directory.exists():
            shutil.rmtree(directory)

    def identity(self, path: Path) -> str:
        """See ``SourceFiles.identity``."""
        return hashlib.sha1(str(path.resolve()).encode("utf-8")).hexdigest()[:16]

    def extract(self, content: bytes, destination: Path, zip_name: str) -> None:
        """See ``SourceFiles.extract``."""
        destination.mkdir(parents=True, exist_ok=True)
        zip_path = destination / zip_name
        zip_path.write_bytes(content)
        with zipfile.ZipFile(zip_path) as zf:
            extract_all(zf, destination)

    @contextmanager
    def scratch(self) -> Iterator[Path]:
        """See ``SourceFiles.scratch``."""
        with tempfile.TemporaryDirectory(prefix="source-fetch-") as tmp:
            yield Path(tmp)

    @contextmanager
    def extracted(self, archive: Path) -> Iterator[Path]:
        """See ``SourceFiles.extracted``."""
        if not archive.is_file():
            raise InvalidProduct(f"{archive} does not exist or is not a file.")
        if not zipfile.is_zipfile(archive):
            raise InvalidProduct(f"{archive.name} is not a zip archive.")
        with self.scratch() as folder:
            with zipfile.ZipFile(archive) as zf:
                extract_all(zf, folder)
            yield folder

    @contextmanager
    def downloaded_archive(self, url: str, timeout: int) -> Iterator[Path]:
        """See ``SourceFiles.downloaded_archive``."""
        with tempfile.TemporaryDirectory(prefix="camtrapdp-archive-fetch-") as tmp:
            zip_path = Path(tmp) / "archive.zip"
            try:
                with httpx.stream("GET", url, follow_redirects=True, timeout=timeout) as response:
                    if response.status_code != 200:
                        raise SourceError(f"Could not download {url}: HTTP {response.status_code}.")
                    with zip_path.open("wb") as f:
                        for chunk in response.iter_bytes():
                            f.write(chunk)
            except httpx.HTTPError as exc:
                raise SourceError(f"Could not download {url}: {exc}") from exc
            if not zipfile.is_zipfile(zip_path):
                raise InvalidProduct(
                    f"{url} is not a valid zip archive — it must be a zip containing the whole Camtrap "
                    "DP package (e.g. camtrapdp-remote.zip), not a bare datapackage.json."
                )
            extracted = Path(tmp) / "extracted"
            extracted.mkdir()
            with zipfile.ZipFile(zip_path) as zf:
                extract_all(zf, extracted)
            yield extracted

    def move(self, source: Path, destination: Path) -> None:
        """See ``SourceFiles.move``."""
        destination.parent.mkdir(parents=True, exist_ok=True)
        self.remove(destination)
        shutil.move(str(source), str(destination))
