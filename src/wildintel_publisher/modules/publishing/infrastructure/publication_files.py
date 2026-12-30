"""PublicationFiles on disk."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from wildintel_publisher.shared import atomic
from wildintel_publisher.modules.publishing.domain.ports import PublicationFiles


class DiskPublicationFiles(PublicationFiles):
    """``PublicationFiles`` on disk."""
    def is_file(self, path: Path) -> bool:
        """See ``PublicationFiles.is_file``."""
        return path.is_file()

    def is_directory(self, path: Path) -> bool:
        """See ``PublicationFiles.is_directory``."""
        return path.is_dir()

    def is_inside(self, path: Path, folder: Path) -> bool:
        """See ``PublicationFiles.is_inside``."""
        return path.resolve().is_relative_to(folder.resolve())

    def make_folder(self, path: Path) -> None:
        """See ``PublicationFiles.make_folder``."""
        path.mkdir(parents=True, exist_ok=True)

    def copy(self, source: Path, target: Path) -> None:
        """See ``PublicationFiles.copy``."""
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)

    def rename(self, source: Path, target: Path) -> None:
        """See ``PublicationFiles.rename``."""
        source.rename(target)

    def remove_tree(self, path: Path) -> None:
        """See ``PublicationFiles.remove_tree``."""
        shutil.rmtree(path, ignore_errors=True)

    def read_json(self, path: Path) -> dict:
        """See ``PublicationFiles.read_json``."""
        return json.loads(path.read_text(encoding="utf-8"))

    def write_json(self, path: Path, data: dict) -> None:
        """See ``PublicationFiles.write_json``."""
        atomic.write_text(path, json.dumps(data, indent=2, ensure_ascii=False))
