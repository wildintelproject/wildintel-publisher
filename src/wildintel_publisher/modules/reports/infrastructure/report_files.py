"""The reports as JSON files in the reports folder: <YYYYMMDD-HHMMSS>_<kind>_<name>.json."""
from __future__ import annotations

import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from wildintel_publisher.modules.reports.domain.ports import KeptReports, ReportError
from wildintel_publisher.shared import atomic


class ReportFiles(KeptReports):
    """KeptReports over a folder, asked each time, so that a change of the settings is seen at once."""

    def __init__(self, root: Callable[[], Path]) -> None:
        """Builds them.

        Args:
            root: Says where the reports folder is.
        """
        self._root = root

    def keep(self, report: dict, kind: str, name: str) -> str:
        """See ``KeptReports.keep``."""
        root = self._root()
        root.mkdir(parents=True, exist_ok=True)
        # The report's own time (UTC): the local one goes back an hour once a year.
        stamp = datetime.fromisoformat(report["created_at"]).strftime("%Y%m%d-%H%M%S")
        report_id = self._claim(root, f"{stamp}_{kind}_{name}")
        path, tmp = root / f"{report_id}.json", root / f"{report_id}.json.tmp"
        try:
            tmp.write_text(json.dumps({**report, "id": report_id}, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(path)
        except BaseException:
            tmp.unlink(missing_ok=True)
            path.unlink(missing_ok=True)
            raise
        return report_id

    def put(self, report: dict) -> None:
        """See ``KeptReports.put``."""
        root = self._root()
        root.mkdir(parents=True, exist_ok=True)
        atomic.write_text(root / f"{report['id']}.json", json.dumps(report, indent=2, ensure_ascii=False))

    @staticmethod
    def _claim(root: Path, wanted: str) -> str:
        """An id nobody else has, taken by creating its file: looking first and writing later lets two take the same one.

        Args:
            root: Folder of the reports.
            wanted: The id wished for.

        Returns:
            It, or it with a number.
        """
        report_id, n = wanted, 1
        while True:
            try:
                (root / f"{report_id}.json").touch(exist_ok=False)
                return report_id
            except FileExistsError:
                n += 1
                report_id = f"{wanted}-{n}"

    def _path(self, report_id: str) -> Path:
        """The file of a report.

        Args:
            report_id: The report.

        Returns:
            Its path.

        Raises:
            ReportError: There is none.
        """
        path = self._root() / f"{report_id}.json"
        if not path.is_file():
            raise ReportError(f"There is no report '{report_id}'.")
        return path

    def read(self, report_id: str) -> dict:
        """See ``KeptReports.read``."""
        return json.loads(self._path(report_id).read_text(encoding="utf-8"))

    def all(self) -> list[dict]:
        """See ``KeptReports.all``."""
        root = self._root()
        out = []
        for path in sorted(root.glob("*.json"), reverse=True) if root.is_dir() else []:
            try:
                out.append(json.loads(path.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
        # By their own time and not by their name: the older ones were named with the local time.
        return sorted(out, key=lambda r: r.get("created_at", ""), reverse=True)

    def delete(self, report_id: str) -> None:
        """See ``KeptReports.delete``."""
        self._path(report_id).unlink()
