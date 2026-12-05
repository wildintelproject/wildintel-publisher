"""The record of a registration, the archive at a URL and the files of a HuggingFace Hub dataset."""
from __future__ import annotations

import json
import tempfile
import zipfile
from pathlib import Path
from typing import Optional

import httpx
from huggingface_hub import upload_file

from wildintel_publisher.modules.gbif.domain.ports import ArchiveInspector, GBIFRecords, HubFiles
from wildintel_publisher.modules.gbif.domain.registry import RECORD_FILENAME
from wildintel_publisher.modules.products.domain.ports import CamtrapArchive
from wildintel_publisher.shared.errors import InvalidProduct, SourceError

DOWNLOAD_TIMEOUT = 60


class JsonRecords(GBIFRecords):
    def read(self, output_dir: Path) -> Optional[dict]:
        path = output_dir / RECORD_FILENAME
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None

    def write(self, output_dir: Path, record: dict) -> None:
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / RECORD_FILENAME).write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")


class DownloadedArchive(ArchiveInspector):
    def __init__(self, archive: CamtrapArchive) -> None:
        self._archive = archive

    def media_paths(self, url: str) -> list[str]:
        with tempfile.TemporaryDirectory(prefix="gbif-archive-validate-") as tmp:
            zip_path = Path(tmp) / "archive.zip"
            try:
                with httpx.stream("GET", url, follow_redirects=True, timeout=DOWNLOAD_TIMEOUT) as response:
                    if response.status_code != 200:
                        raise SourceError(f"Could not download {url}: HTTP {response.status_code}.")
                    with zip_path.open("wb") as f:
                        for chunk in response.iter_bytes():
                            f.write(chunk)
            except httpx.HTTPError as exc:
                raise SourceError(f"Could not download {url}: {exc}") from exc
            if not zipfile.is_zipfile(zip_path):
                raise InvalidProduct(
                    f"{url} is not a valid zip archive. GBIF's CAMTRAP_DP crawler downloads this URL "
                    "and tries to decompress it, so it must be a zip containing the whole Camtrap DP "
                    "package (e.g. camtrapdp-remote.zip) — not a bare datapackage.json, which downloads "
                    "fine but then fails to decompress, silently, with nothing ever crawled."
                )
            return self._archive.validate(zip_path)


class HuggingFaceFiles(HubFiles):
    def upload(self, *, repo_id: str, token: str, name: str, path: Path, message: str) -> None:
        upload_file(
            path_or_fileobj=str(path), path_in_repo=name, repo_id=repo_id, repo_type="dataset",
            token=token, commit_message=message,
        )
