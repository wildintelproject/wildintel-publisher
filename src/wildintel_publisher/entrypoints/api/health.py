"""FastAPI router — health check and version info."""
from fastapi import APIRouter

from wildintel_publisher.shared import releases

router = APIRouter(tags=["health"])


@router.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/api/version")
def version() -> dict:
    return {"current": releases.current_version()}


@router.get("/api/version/check")
async def version_check() -> dict:
    """Whether a newer web-app release exists (see shared.releases.check_for_update)."""
    return await releases.check_for_update()
