"""A local YOLO dataset: a working copy for the session, its metadata and its checks."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wildintel_publisher.modules.products.domain.envelope import YOLO
from wildintel_publisher.modules.products.domain.ports import YoloDatasets, YoloService
from wildintel_publisher.modules.reports.domain.ports import ReportsService
from wildintel_publisher.modules.sessions.domain.ports import SessionsService


class YoloUseCases(YoloService):
    """YoloService over the datasets on disk, keeping its working copy in a session and its checks as a report."""

    def __init__(self, datasets: YoloDatasets, sessions: SessionsService, reports: ReportsService) -> None:
        self._datasets, self._sessions, self._reports = datasets, sessions, reports

    def resolve_local_source(self, path: str, *, task_id: str | None = None) -> dict[str, Any]:
        # "taskId" is always given back, so that a failed attempt is retried in the same session.
        """Makes the working copy of a local dataset in a session and checks it; a dataset that is not valid is
        said in "error", not raised.
        """
        task_id = task_id or self._sessions.new_task_id()
        output_dir = self._sessions.session_dir(task_id) / "source"
        fetch = {"source_type": "local", "params": {"path": path}, "output_dir": str(output_dir), "input_dir": None}

        def keep(status: str, error: str | None) -> None:
            self._sessions.write_fetch_phase(
                task_id, product_type=YOLO, source_type="local", fetch=fetch, status=status, error=error,
            )

        try:
            working_dir = self._datasets.create_working_copy(Path(path), output_dir)
            self._datasets.check(working_dir)
            fetch["input_dir"] = str(working_dir)
            keep("done", None)
            return {"status": "valid", "workingDir": str(working_dir), "sourceDir": path, "taskId": task_id, "error": None}
        except RuntimeError as exc:
            keep("error", str(exc))
            return {"status": "invalid", "workingDir": None, "sourceDir": path, "taskId": task_id, "error": str(exc)}

    def read_data_yaml_fields(self, input_dir: Path) -> dict[str, Any]:
        """The editable keys of data.yaml, with the classes, the images per split and the warnings."""
        warnings = self._datasets.check(input_dir)
        return {
            **self._datasets.read_fields(input_dir),
            "class_names": self._datasets.class_names(input_dir),
            "split_image_counts": self._datasets.split_image_counts(input_dir),
            "warnings": warnings,
        }

    def update_data_yaml(self, input_dir: Path, fields: Any) -> None:
        """Writes the edited keys in the working copy's data.yaml."""
        self._datasets.update_fields(input_dir, fields)

    def structure_checks(self, input_dir: Path) -> dict[str, Any]:
        """Each structural requirement, and whether all hold."""
        checks = self._datasets.structure_checks(input_dir)
        return {"checks": checks, "ok": all(c["ok"] for c in checks)}

    def run_deep_checks(self, input_dir: Path, checks: list[str]) -> dict[str, Any]:
        """Runs the checks over every image and keeps them as a report."""
        results = self._datasets.deep_checks(input_dir, checks)
        structure = self._datasets.structure_checks(input_dir)
        report_id = self._reports.save_checks(self._datasets.root(input_dir), YOLO, structure, results)
        return {"results": results, "report_id": report_id}
