"""FastAPI router — YOLO (AI Dataset) sources: a session-owned working copy
of a local dataset, and the wizard's metadata editor for the keys this tool
adds to its data.yaml (see YoloService)."""
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.products.infrastructure.api_schemas import (
    LocalSourceResolveRequest,
    UpdateDataYamlRequest,
    YoloDeepChecksRequest,
    YoloStructureCheckRequest,
)
from wildintel_publisher.modules.products.domain.ports import YoloService
from wildintel_publisher.modules.products.infrastructure.api_schemas import (
    DataYamlFieldsAnswer,
    DeepChecksAnswer,
    StructureChecksAnswer,
)
from wildintel_publisher.shared.answers import (
    LocalSourceAnswer,
    OkAnswer,
)

router = APIRouter(prefix="/api/yolo", tags=["yolo"], route_class=DishkaSyncRoute)


@router.post("/resolve-local-source", response_model=LocalSourceAnswer, response_model_exclude_unset=True)
def resolve_local_source(req: LocalSourceResolveRequest, yolo: FromDishka[YoloService]) -> dict:
    """Copies req.path's data.yaml into a session-owned working directory
    (images/labels stay where they are) and validates the dataset — same
    contract as /api/camtrapdp/resolve-local-source."""
    return yolo.resolve_local_source(req.path, task_id=req.session_task_id)


@router.get("/data-yaml-fields", response_model=DataYamlFieldsAnswer, response_model_exclude_unset=True)
def data_yaml_fields(path: str, yolo: FromDishka[YoloService]) -> dict:
    """title/description/version/homepage/license/authors from
    <path>/data.yaml, plus its classes, images per split and validation
    warnings — works before generate-metadata has ever run."""
    try:
        return yolo.read_data_yaml_fields(Path(path))
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/update-data-yaml", response_model=OkAnswer, response_model_exclude_unset=True)
def update_data_yaml(req: UpdateDataYamlRequest, yolo: FromDishka[YoloService]) -> dict:
    """Writes the edited metadata keys into <req.input_dir>/data.yaml (the
    working copy). Meant to be called BEFORE /api/camtrapdp/generate-metadata,
    which re-reads them from there."""
    try:
        yolo.update_data_yaml(Path(req.input_dir), req.fields())
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True}


@router.post("/structure-check", response_model=StructureChecksAnswer, response_model_exclude_unset=True)
def structure_check(req: YoloStructureCheckRequest, yolo: FromDishka[YoloService]) -> dict:
    """How the dataset stands on each requirement of a YOLO structure (data.yaml, its splits and classes, the
    images, the label files) — one entry each, so the wizard can show what was read and what is wrong."""
    return yolo.structure_checks(Path(req.input_dir))


@router.post("/deep-checks", response_model=DeepChecksAnswer, response_model_exclude_unset=True)
def deep_checks(req: YoloDeepChecksRequest, yolo: FromDishka[YoloService]) -> dict:
    """Runs the deeper checks over every image (see yolo_adapter.DEEP_CHECKS) and keeps the report of the run."""
    try:
        return yolo.run_deep_checks(Path(req.input_dir), req.checks)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
