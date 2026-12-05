"""ExportFiles on disk."""
from __future__ import annotations

import json
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import yaml

from wildintel_publisher.modules.repositories.hfh.domain.ports import ExportFiles


class DiskExportFiles(ExportFiles):
    """``ExportFiles`` on disk."""
    def is_directory(self, path: Path) -> bool:
        """See ``ExportFiles.is_directory``."""
        return path.is_dir()

    def is_file(self, path: Path) -> bool:
        """See ``ExportFiles.is_file``."""
        return path.is_file()

    def set_repo_id_in_readme(self, readme: Path, placeholder: str, repo_id: str) -> None:
        """See ``ExportFiles.set_repo_id_in_readme``."""
        if readme.is_file():
            readme.write_text(readme.read_text(encoding="utf-8").replace(placeholder, repo_id), encoding="utf-8")

    def set_url_in_citation(self, citation: Path, url: str) -> None:
        """See ``ExportFiles.set_url_in_citation``."""
        if not citation.is_file():
            return
        data = yaml.safe_load(citation.read_text(encoding="utf-8")) or {}
        data["url"] = url
        citation.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")

    def write_record(self, output_dir: Path, name: str, record: dict) -> None:
        """See ``ExportFiles.write_record``."""
        (output_dir / name).write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")

    def copy_present(self, names: list[str], source_dir: Path, target_dir: Path) -> None:
        """See ``ExportFiles.copy_present``."""
        for name in names:
            if (source_dir / name).is_file():
                shutil.copy2(source_dir / name, target_dir / name)

    def lines(self, path: Path) -> list[str] | None:
        """See ``ExportFiles.lines``."""
        return path.read_text(encoding="utf-8").splitlines() if path.is_file() else None

    def write_lines(self, path: Path, lines: list[str]) -> None:
        """See ``ExportFiles.write_lines``."""
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def delete(self, path: Path) -> None:
        """See ``ExportFiles.delete``."""
        path.unlink(missing_ok=True)

    @contextmanager
    def scratch_folder(self, prefix: str) -> Iterator[Path]:
        """See ``ExportFiles.scratch_folder``."""
        folder = Path(tempfile.mkdtemp(prefix=prefix))
        try:
            yield folder
        finally:
            shutil.rmtree(folder, ignore_errors=True)
