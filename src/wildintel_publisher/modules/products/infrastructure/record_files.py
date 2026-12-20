"""RecordFiles on disk."""
from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator, Optional

import yaml

from wildintel_publisher.modules.products.domain.ports import RecordFiles


class DiskRecordFiles(RecordFiles):
    """``RecordFiles`` on disk."""
    def is_directory(self, path: Path) -> bool:
        """See ``RecordFiles.is_directory``."""
        return path.is_dir()

    def is_file(self, path: Path) -> bool:
        """See ``RecordFiles.is_file``."""
        return path.is_file()

    def read_record(self, output_dir: Path, name: str) -> Optional[dict]:
        """See ``RecordFiles.read_record``."""
        path = output_dir / name
        return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None

    def write_record(self, output_dir: Path, name: str, record: dict) -> None:
        """See ``RecordFiles.write_record``."""
        (output_dir / name).write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")

    def files(self, directory: Path) -> list[Path]:
        """See ``RecordFiles.files``."""
        return sorted(p for p in directory.iterdir() if p.is_file())

    def size(self, path: Path) -> int:
        """See ``RecordFiles.size``."""
        return path.stat().st_size

    def md5(self, path: Path) -> str:
        with path.open("rb") as handle:
            return hashlib.file_digest(handle, "md5").hexdigest()

    def replace_text(self, path: Path, old: str, new: str) -> None:
        """See ``RecordFiles.replace_text``."""
        if path.is_file():
            path.write_text(path.read_text(encoding="utf-8").replace(old, new), encoding="utf-8")

    def set_notes(self, citation_path: Path, notes: str) -> None:
        """See ``RecordFiles.set_notes``."""
        data = yaml.safe_load(citation_path.read_text(encoding="utf-8")) or {}
        data["notes"] = notes
        citation_path.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")

    def copy_present(self, names: list[str], source_dir: Path, target_dir: Path) -> None:
        """See ``RecordFiles.copy_present``."""
        for name in names:
            if (source_dir / name).is_file():
                shutil.copy2(source_dir / name, target_dir / name)

    @contextmanager
    def scratch_folder(self, prefix: str) -> Iterator[Path]:
        """See ``RecordFiles.scratch_folder``."""
        folder = Path(tempfile.mkdtemp(prefix=prefix))
        try:
            yield folder
        finally:
            shutil.rmtree(folder, ignore_errors=True)
