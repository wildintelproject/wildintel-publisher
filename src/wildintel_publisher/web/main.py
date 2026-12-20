"""
WildINTEL Publisher — FastAPI backend entry point.

Creates the app, registers middleware and routers, mounts static files.
"""
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from dishka import Container
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from wildintel_publisher.shared import output
from wildintel_publisher.entrypoints import wiring
from wildintel_publisher.entrypoints.api import problems, reports
from wildintel_publisher.web.access import LocalAccess
from wildintel_publisher.web.settings import configure_logging, settings
from wildintel_publisher.entrypoints.api import (
    agouti,
    ai_model,
    image_gallery,
    app_settings,
    b2share,
    backup,
    camtrapdp,
    camtrapdp_source,
    flows,
    fs,
    gbif,
    health,
    hfh,
    product,
    publications,
    publish,
    s3,
    software,
    trapper,
    yolo,
    zenodo,
)

configure_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """At start, what the products say as they are prepared goes to the log, not to a terminal.

    Args:
        _app: The app.
    """
    output.use_log()
    try:
        yield
    finally:
        output.use_terminal()


# The routers of the API, in the order they are registered.
ROUTERS = [
    health.router,
    app_settings.router,
    backup.router,
    trapper.router,
    agouti.router,
    camtrapdp.router,
    camtrapdp_source.router,
    flows.router,
    fs.router,
    hfh.router,
    zenodo.router,
    b2share.router,
    gbif.router,
    product.router,
    publications.router,
    publish.router,
    software.router,
    yolo.router,
    ai_model.router,
    image_gallery.router,
    s3.router,
    reports.router,
]


def _static_dir() -> Path | None:
    """Where the built frontend is.

    Returns:
        The folder, or None if it was not built.
    """
    if getattr(sys, "frozen", False):
        candidate = Path(sys._MEIPASS) / "static"  # type: ignore[attr-defined]
    else:
        # src/wildintel_publisher/web/main.py → the repository's frontend/dist
        candidate = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    return candidate if candidate.exists() else None


def create_app(container: Container) -> FastAPI:
    """Makes the app: the errors as problem details, the middleware, the routers, the modules for the routers and the built frontend.

    Args:
        container: The modules, given to the routers that ask for them as ``FromDishka[...]`` (see entrypoints/wiring).

    Returns:
        The app.
    """
    app = FastAPI(title="WildINTEL Publisher API", lifespan=lifespan, responses=problems.RESPONSES)
    problems.describe(app)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # Added last, so it runs first: only this computer's names, only the app's own pages for what changes something and, when
    # the app was started with a token, only who has its cookie (see web.access).
    app.add_middleware(LocalAccess, allowed_hosts=settings.allowed_hosts, trusted_origins=settings.cors_origins)
    problems.install(app)  # every error is a problem detail (RFC 9457)
    for router in ROUTERS:
        app.include_router(router)
    setup_dishka(container, app)

    static_dir = _static_dir()
    if static_dir is not None:
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")
    return app


app = create_app(wiring.make_app_container())
