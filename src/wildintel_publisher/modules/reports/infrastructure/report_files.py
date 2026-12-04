"""The reports as JSON files in the reports folder: <YYYYMMDD-HHMMSS>_<kind>_<name>.json."""
from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from wildintel_publisher.modules.reports.domain.ports import KeptReports, ReportError


class ReportFiles(KeptReports):
    """KeptReports over a folder, asked each time, so that a change of the settings is seen at once."""

    def __init__(self, root: Callable[[], Path]) -> None:
        self._root = root

    def keep(self, report: dict, kind: str, name: str) -> str:
        root = self._root()
        root.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        report_id, n = f"{stamp}_{kind}_{name}", 1
        while (root / f"{report_id}.json").exists():
            n += 1
            report_id = f"{stamp}_{kind}_{name}-{n}"
        tmp = root / f"{report_id}.json.tmp"
        tmp.write_text(json.dumps({**report, "id": report_id}, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(root / f"{report_id}.json")
        return report_id

    def _path(self, report_id: str) -> Path:
        path = self._root() / f"{report_id}.json"
        if not path.is_file():
            raise ReportError(f"There is no report '{report_id}'.")
        return path

    def read(self, report_id: str) -> dict:
        return json.loads(self._path(report_id).read_text(encoding="utf-8"))

    def all(self) -> list[dict]:
        root = self._root()
        out = []
        for path in sorted(root.glob("*.json"), reverse=True) if root.is_dir() else []:
            try:
                out.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
        return out

    def delete(self, report_id: str) -> None:
        self._path(report_id).unlink()
