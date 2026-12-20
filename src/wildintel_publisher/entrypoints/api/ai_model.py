"""FastAPI router — AI model sources: a session-owned working copy of a local model, and the editor of its model.yaml."""
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.products.domain.ports import ModelService
from wildintel_publisher.modules.products.infrastructure.api_schemas import (
    LocalSourceResolveRequest,
    ModelCardAnswer,
    UpdateModelCardRequest,
)
from wildintel_publisher.shared.answers import LocalSourceAnswer, OkAnswer

router = APIRouter(prefix="/api/ai-model", tags=["ai-model"], route_class=DishkaSyncRoute)


@router.post("/resolve-source", response_model=LocalSourceAnswer, response_model_exclude_unset=True)
def resolve_source(req: LocalSourceResolveRequest, models: FromDishka[ModelService]) -> dict:
    """Takes a model as source: a folder, a zip or the address of a zip.

    \f

    Args:
        req: The request.
        models: The model use cases.

    Returns:
        See ``ModelService.resolve_source``.
    """
    return models.resolve_source(req.path, task_id=req.session_task_id)


@router.get("/card", response_model=ModelCardAnswer, response_model_exclude_unset=True)
def card(path: str, models: FromDishka[ModelService]) -> dict:
    """What model.yaml says, and the files of weights.

    \f

    Args:
        path: The working copy.
        models: The model use cases.

    Returns:
        Them.

    Raises:
        HTTPException: 400, it cannot be read.
    """
    try:
        return models.read_card(Path(path))
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/update-card", response_model=OkAnswer, response_model_exclude_unset=True)
def update_card(req: UpdateModelCardRequest, models: FromDishka[ModelService]) -> dict:
    """Writes model.yaml in the working copy. It is meant to be called before generating the metadata.

    \f

    Args:
        req: The request.
        models: The model use cases.

    Returns:
        ``ok``.
    """
    models.update_card(Path(req.input_dir), req.card)
    return {"ok": True}
