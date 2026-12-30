"""A YOLO dataset of a folder or a zip: a working copy for the session, its metadata and its checks."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from wildintel_publisher.modules.products.domain.envelope import YOLO
from wildintel_publisher.modules.products.domain.ports import YoloDatasets, YoloService
from wildintel_publisher.modules.products.domain.yolo_source import SOURCE_TYPES, source_kind, without_credentials
from wildintel_publisher.modules.reports.domain.ports import ReportsService
from wildintel_publisher.modules.sessions.domain.ports import SessionsService


class YoloUseCases(YoloService):
    """The datasets on disk, with the working copy in a session and the checks as a report. See ``YoloService``."""

    def __init__(self, datasets: YoloDatasets, sessions: SessionsService, reports: ReportsService) -> None:
        """Puts the use cases together.

        Args:
            datasets: The datasets on disk.
            sessions: The sessions.
            reports: The reports.
        """
        self._datasets, self._sessions, self._reports = datasets, sessions, reports

    def resolve_local_source(self, path: str, *, task_id: str | None = None) -> dict[str, Any]:
        # "taskId" is always given back, so that a failed attempt is retried in the same session.
        """See ``YoloService.resolve_local_source``.

        A dataset that is not valid is told in ``error``, not raised. ``taskId`` is always given, so that a failed attempt is retried in
        the same session.
        """
        task_id = task_id or self._sessions.new_task_id()
        session = self._sessions.session_dir(task_id)
        output_dir = session / "source"
        path = path.strip()
        kind = source_kind(path)
        source_type = SOURCE_TYPES[kind]
        shown = without_credentials(path)  # an address with a password is refused, and not kept either
        fetch = {
            "source_type": source_type, "params": {"url" if kind == "url" else "path": shown},
            "output_dir": str(output_dir), "input_dir": None,
        }

        def keep(status: str, error: str | None) -> None:
            """Writes how the attempt went in the session.

            Args:
                status: ``done`` or ``error``.
                error: Why.
            """
            self._sessions.write_fetch_phase(
                task_id, product_type=YOLO, source_type=source_type, fetch=fetch, status=status, error=error,
            )

        answer: dict[str, Any] = {"workingDir": None, "sourceDir": shown, "datasetDir": None, "taskId": task_id}
        try:
            # A folder with no data.yaml and one NDJSON file is read through that file.
            file = self._datasets.ndjson_in(Path(path).expanduser()) if kind == "folder" else None
            if file is not None:
                dataset = self._datasets.extract_source(str(file), session / "dataset")
            else:
                dataset = Path(path) if kind == "folder" else self._datasets.extract_source(path, session / "dataset")
            answer["datasetDir"] = str(dataset)
            working_dir = self._datasets.create_working_copy(dataset, output_dir)
            self._datasets.check(working_dir)
            fetch["input_dir"] = str(working_dir)
            keep("done", None)
            return {**answer, "status": "valid", "workingDir": str(working_dir), "error": None}
        except RuntimeError as exc:
            keep("error", str(exc))
            return {**answer, "status": "invalid", "error": str(exc)}

    def read_data_yaml_fields(self, input_dir: Path) -> dict[str, Any]:
        """See ``YoloService.read_data_yaml_fields``."""
        warnings = self._datasets.check(input_dir)
        return {
            **self._datasets.read_fields(input_dir),
            "class_names": self._datasets.class_names(input_dir),
            "split_image_counts": self._datasets.split_image_counts(input_dir),
            "warnings": warnings,
        }

    def update_data_yaml(self, input_dir: Path, fields: Any) -> None:
        """See ``YoloService.update_data_yaml``."""
        self._datasets.update_fields(input_dir, fields)

    def remove_gps(self, input_dir: Path, remove: bool | None) -> bool:
        """See ``YoloService.remove_gps``."""
        if remove is not None:
            self._datasets.set_remove_gps(input_dir, remove)
        return self._datasets.removes_gps(input_dir)

    def structure_checks(self, input_dir: Path) -> dict[str, Any]:
        """See ``YoloService.structure_checks``."""
        checks = self._datasets.structure_checks(input_dir)
        return {"checks": checks, "ok": all(c["ok"] for c in checks)}

    def run_deep_checks(self, input_dir: Path, checks: list[str]) -> dict[str, Any]:
        """See ``YoloService.run_deep_checks``."""
        results = self._datasets.deep_checks(input_dir, checks)
        structure = self._datasets.structure_checks(input_dir)
        report_id = self._reports.save_checks(self._datasets.root(input_dir), YOLO, structure, results)
        return {"results": results, "report_id": report_id}
