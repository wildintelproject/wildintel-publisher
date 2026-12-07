"""FastAPI router — the record of what has been published."""
from dataclasses import asdict
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.publications.domain.ports import PublicationsService
from wildintel_publisher.modules.publications.infrastructure.api_schemas import (
    AddPublishedRequest,
    AppliedChangesAnswer,
    ApplyChangesRequest,
    CompareRequest,
    ComparisonAnswer,
    RecordAnswer,
)
from wildintel_publisher.modules.publishing.domain.ports import PublishingService
from wildintel_publisher.shared.answers import OkAnswer

router = APIRouter(prefix="/api/publications", tags=["publications"], route_class=DishkaSyncRoute)


@router.get("", response_model=list[RecordAnswer], response_model_exclude_unset=True)
def list_records(publications: FromDishka[PublicationsService]) -> list[dict]:
    """Every published product, the last updated first.

    \f

    Args:
        publications: The records.

    Returns:
        Them.
    """
    return publications.list_records()


@router.post("/add", response_model=RecordAnswer, response_model_exclude_unset=True)
def add_published(
    req: AddPublishedRequest, publications: FromDishka[PublicationsService], publishing: FromDishka[PublishingService],
) -> dict:
    """Adds something published before there were records, by its DOI, address or id in one repository.

    \f

    Args:
        req: The type and the identifier.
        publications: The records.
        publishing: Publishing, which looks it up.

    Returns:
        The record.

    Raises:
        HTTPException: 422 if the identifier is not one, 404 if it cannot be read, 400 if it is already there.
    """
    try:
        found = publishing.find_previous_version(req.repo, req.identifier)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(404, str(exc)) from exc
    try:
        return publications.add_published(req.product_type, asdict(found))
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.delete("/{record_id}", response_model=OkAnswer, response_model_exclude_unset=True)
def forget(record_id: str, publications: FromDishka[PublicationsService]) -> dict:
    """Removes a record from the list. What was published stays published.

    \f

    Args:
        record_id: The record.
        publications: The records.

    Returns:
        ``ok``.
    """
    publications.forget(record_id)
    return {"ok": True}


@router.post("/{record_id}/changes", response_model=AppliedChangesAnswer, response_model_exclude_unset=True)
def apply_changes(record_id: str, req: ApplyChangesRequest, publications: FromDishka[PublicationsService]) -> dict:
    """The changes made before, over what the source gives now.

    \f

    Args:
        record_id: The record.
        req: The fields now.
        publications: The records.

    Returns:
        The values to apply and the conflicts.

    Raises:
        HTTPException: 404.
    """
    try:
        return publications.apply_changes(record_id, req.section, req.fields)
    except KeyError as exc:
        raise HTTPException(404, str(exc.args[0])) from exc


@router.post("/{record_id}/compare", response_model=ComparisonAnswer, response_model_exclude_unset=True)
def compare(record_id: str, req: CompareRequest, publications: FromDishka[PublicationsService]) -> dict:
    """How much the product holds beside what the last version held.

    \f

    Args:
        record_id: The record.
        req: The product.
        publications: The records.

    Returns:
        Both counts.

    Raises:
        HTTPException: 404.
    """
    try:
        return publications.compare(record_id, Path(req.input_dir))
    except KeyError as exc:
        raise HTTPException(404, str(exc.args[0])) from exc
