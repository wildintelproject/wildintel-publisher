"""FastAPI router — health check and version info."""
from fastapi import APIRouter

from wildintel_publisher.shared import releases
from wildintel_publisher.entrypoints.api.api_schemas import (
    HealthAnswer,
    VersionAnswer,
    VersionCheckAnswer,
)

router = APIRouter(tags=["health"])


@router.get("/api/health", response_model=HealthAnswer, response_model_exclude_unset=True)
def health() -> dict:
    """Whether the app answers.

    \f

    Returns:
        ``status``.
    """
    return {"status": "ok"}


@router.get("/api/version", response_model=VersionAnswer, response_model_exclude_unset=True)
def version() -> dict:
    """The version of the app that runs.

    \f

    Returns:
        ``current``.
    """
    return {"current": releases.current_version()}


@router.get("/api/version/check", response_model=VersionCheckAnswer, response_model_exclude_unset=True)
async def version_check() -> dict:
    """Whether a newer release of the web app exists.

    \f

    Returns:
        See ``shared.releases.check_for_update``.
    """
    return await releases.check_for_update()
