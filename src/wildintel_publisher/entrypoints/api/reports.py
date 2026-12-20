"""FastAPI router — the reports (modules.reports), at /api/reports."""
from collections.abc import Callable
from typing import TypeVar

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException, Response

from wildintel_publisher.modules.reports.domain.ports import BadFormat, ReportError, ReportsService
from wildintel_publisher.modules.reports.infrastructure.api_schemas import (
    DeletedReportAnswer,
    ReportAnswer,
    ReportSummaryAnswer,
)

router = APIRouter(prefix="/api/reports", tags=["reports"], route_class=DishkaSyncRoute)
Reports = FromDishka[ReportsService]
T = TypeVar("T")


def _http(call: Callable[[], T]) -> T:
    """What the module refuses, as the HTTP answer.

    Args:
        call: What is asked of the module.

    Returns:
        What it gives.

    Raises:
        HTTPException: 404 for a report that is not there, 400 for a format it is not had as.
    """
    try:
        return call()
    except ReportError as exc:
        raise HTTPException(404, str(exc)) from exc
    except BadFormat as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("", response_model=list[ReportSummaryAnswer], response_model_exclude_unset=True)
def list_reports(reports: Reports) -> list[dict]:
    """What each report says of itself, newest first.\f

    Args:
        reports: The module.

    Returns:
        The summaries.
    """
    return reports.list()


@router.get("/{report_id}", response_model=ReportAnswer, response_model_exclude_unset=True)
def get_report(report_id: str, reports: Reports) -> dict:
    """A report, whole.\f

    Args:
        report_id: The report.
        reports: The module.

    Returns:
        The report.

    Raises:
        HTTPException: 404 if it is not there.
    """
    return _http(lambda: reports.read(report_id))


@router.get("/{report_id}/download", response_class=Response, responses={200: {"content": {"application/json": {}, "text/csv": {}}}})
def download_report(report_id: str, reports: Reports, format: str = "json") -> Response:
    """The report as a file: its own JSON, or a CSV with a row per entry.\f

    Args:
        report_id: The report.
        reports: The module.
        format: ``json`` or ``csv``.

    Returns:
        The file, as an attachment.

    Raises:
        HTTPException: 404 if it is not there, 400 for another format.
    """
    body, media_type = _http(lambda: reports.as_file(report_id, format))
    return Response(body, media_type=media_type, headers={"Content-Disposition": f'attachment; filename="{report_id}.{format}"'})


@router.delete("/{report_id}", response_model=DeletedReportAnswer, response_model_exclude_unset=True)
def delete_report(report_id: str, reports: Reports) -> dict:
    """Removes a report.\f

    Args:
        report_id: The report.
        reports: The module.

    Returns:
        ``status``: ``ok``.

    Raises:
        HTTPException: 404 if it is not there.
    """
    _http(lambda: reports.delete(report_id))
    return {"status": "ok"}
