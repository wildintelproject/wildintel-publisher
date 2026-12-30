"""FastAPI router — YOLO (AI Dataset) sources: a session-owned working copy
of a local dataset, and the wizard's metadata editor for the keys this tool
adds to its data.yaml (see YoloService)."""
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.products.infrastructure.api_schemas import (
    LocalSourceResolveRequest,
    UpdateDataYamlRequest,
    YoloDeepChecksRequest, YoloRemoveGpsAnswer, YoloRemoveGpsRequest,
    YoloStructureCheckRequest,
)
from wildintel_publisher.modules.products.domain.ports import YoloService
from wildintel_publisher.modules.products.infrastructure.api_schemas import (
    DataYamlFieldsAnswer,
    DeepChecksAnswer,
    StructureChecksAnswer,
)
from wildintel_publisher.modules.publications.domain.ports import PublicationsService
from wildintel_publisher.shared.answers import (
    LocalSourceAnswer,
    OkAnswer,
)

router = APIRouter(prefix="/api/yolo", tags=["yolo"], route_class=DishkaSyncRoute)


@router.post("/resolve-local-source", response_model=LocalSourceAnswer, response_model_exclude_unset=True)
def resolve_local_source(req: LocalSourceResolveRequest, yolo: FromDishka[YoloService]) -> dict:
    """Takes a local YOLO dataset as source, and validates it.

    Only data.yaml is copied to a working folder of the session; images and labels stay where they are.

    \f

    Args:
        req: The request.
        yolo: The YOLO use cases.

    Returns:
        See ``YoloService.resolve_local_source``.
    """
    return yolo.resolve_local_source(req.path, task_id=req.session_task_id)


@router.get("/data-yaml-fields", response_model=DataYamlFieldsAnswer, response_model_exclude_unset=True)
def data_yaml_fields(path: str, yolo: FromDishka[YoloService]) -> dict:
    """The editable keys of data.yaml, with the classes, the images per split and the warnings.

    \f

    Args:
        path: The working copy.
        yolo: The YOLO use cases.

    Returns:
        Them.

    Raises:
        HTTPException: 400, the dataset cannot be read.
    """
    try:
        return yolo.read_data_yaml_fields(Path(path))
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/update-data-yaml", response_model=OkAnswer, response_model_exclude_unset=True)
def update_data_yaml(
    req: UpdateDataYamlRequest, yolo: FromDishka[YoloService], publications: FromDishka[PublicationsService],
) -> dict:
    """Writes the edited keys in the working copy of data.yaml.

    It is meant to be called before generating the metadata.

    \f

    Args:
        req: The request.
        yolo: The YOLO use cases.
        publications: The record of publications.

    Returns:
        ``ok``.

    Raises:
        HTTPException: 400.
    """
    try:
        if req.session_task_id:
            publications.note_source_values(req.session_task_id, "data_yaml", yolo.read_data_yaml_fields(Path(req.input_dir)))
        yolo.update_data_yaml(Path(req.input_dir), req.fields())
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True}


@router.post("/structure-check", response_model=StructureChecksAnswer, response_model_exclude_unset=True)
def structure_check(req: YoloStructureCheckRequest, yolo: FromDishka[YoloService]) -> dict:
    """How the dataset stands on each requirement of a YOLO structure.

    \f

    Args:
        req: The request.
        yolo: The YOLO use cases.

    Returns:
        One entry each.
    """
    return yolo.structure_checks(Path(req.input_dir))


@router.post("/deep-checks", response_model=DeepChecksAnswer, response_model_exclude_unset=True)
def deep_checks(
    req: YoloDeepChecksRequest, yolo: FromDishka[YoloService], publications: FromDishka[PublicationsService],
) -> dict:
    """Runs the deeper checks over every image and keeps the report.

    \f

    Args:
        req: The request.
        yolo: The YOLO use cases.
        publications: The record of publications.

    Returns:
        The results.

    Raises:
        HTTPException: 400.
    """
    try:
        results = yolo.run_deep_checks(Path(req.input_dir), req.checks)
        if req.session_task_id and req.strictness:
            publications.note_checks(req.session_task_id, dict(req.strictness))
        return results
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/remove-gps", response_model=YoloRemoveGpsAnswer, response_model_exclude_unset=True)
def remove_gps(req: YoloRemoveGpsRequest, yolo: FromDishka[YoloService]) -> dict:
    """Reads or changes whether the GPS position is removed from the published images.

    \f

    Args:
        req: The request.
        yolo: The YOLO use cases.

    Returns:
        The value.

    Raises:
        HTTPException: 400, the dataset cannot be read.
    """
    try:
        return {"remove": yolo.remove_gps(Path(req.input_dir), req.remove)}
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
