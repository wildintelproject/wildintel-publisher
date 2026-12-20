"""FastAPI router — health check and version info."""
from dishka.integrations.fastapi import DishkaSyncRoute
from fastapi import APIRouter

from dishka.integrations.fastapi import FromDishka
from wildintel_publisher.modules.updates.domain.ports import UpdatesService
from wildintel_publisher.entrypoints.api.api_schemas import (
    HealthAnswer,
    VersionAnswer,
    VersionCheckAnswer,
)

router = APIRouter(tags=["health"], route_class=DishkaSyncRoute)


@router.get("/api/health", response_model=HealthAnswer, response_model_exclude_unset=True)
def health() -> dict:
    """Whether the app answers.

    \f

    Returns:
        ``status``.
    """
    return {"status": "ok"}


@router.get("/api/version", response_model=VersionAnswer, response_model_exclude_unset=True)
def version(updates: FromDishka[UpdatesService]) -> dict:
    """The version of the app that runs.

    \f

    Returns:
        ``current``.
    """
    return {"current": updates.current_version()}


@router.get("/api/version/check", response_model=VersionCheckAnswer, response_model_exclude_unset=True)
async def version_check(updates: FromDishka[UpdatesService]) -> dict:
    """Whether a newer release of the web app exists.

    \f

    Returns:
        See ``UpdatesService.check_for_update``.
    """
    return await updates.check_for_update()
