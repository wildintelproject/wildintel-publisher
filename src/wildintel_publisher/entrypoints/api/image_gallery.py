"""FastAPI router — image gallery sources: a session-owned working copy of local images, and the editor of gallery.yaml."""
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.products.domain.ports import GalleryService
from wildintel_publisher.modules.products.infrastructure.api_schemas import (
    GalleryCardAnswer,
    GalleryCatalogAnswer,
    LocalSourceResolveRequest,
    UpdateGalleryCardRequest,
    UpdateGalleryCatalogRequest,
)
from wildintel_publisher.shared.answers import LocalSourceAnswer, OkAnswer
from wildintel_publisher.shared.errors import InvalidProduct

router = APIRouter(prefix="/api/image-gallery", tags=["image-gallery"], route_class=DishkaSyncRoute)


@router.post("/resolve-source", response_model=LocalSourceAnswer, response_model_exclude_unset=True)
def resolve_source(req: LocalSourceResolveRequest, galleries: FromDishka[GalleryService]) -> dict:
    """Takes a gallery as source: a folder of images, a zip or the address of a zip.

    \f

    Args:
        req: The request.
        galleries: The gallery use cases.

    Returns:
        See ``GalleryService.resolve_source``.
    """
    return galleries.resolve_source(req.path, task_id=req.session_task_id)


@router.get("/card", response_model=GalleryCardAnswer, response_model_exclude_unset=True)
def card(path: str, galleries: FromDishka[GalleryService]) -> dict:
    """What gallery.yaml says, and the images in numbers.

    \f

    Args:
        path: The working copy.
        galleries: The gallery use cases.

    Returns:
        Them.

    Raises:
        HTTPException: 400, it cannot be read.
    """
    try:
        return galleries.read_card(Path(path))
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/update-card", response_model=OkAnswer, response_model_exclude_unset=True)
def update_card(req: UpdateGalleryCardRequest, galleries: FromDishka[GalleryService]) -> dict:
    """Writes gallery.yaml in the working copy. It is meant to be called before generating the metadata.

    \f

    Args:
        req: The request.
        galleries: The gallery use cases.

    Returns:
        ``ok``.
    """
    galleries.update_card(Path(req.input_dir), req.card)
    return {"ok": True}


@router.get("/catalog", response_model=GalleryCatalogAnswer, response_model_exclude_unset=True)
def catalog(path: str, galleries: FromDishka[GalleryService]) -> dict:
    """The catalog.csv of the working copy and the images it can describe.

    \f

    Args:
        path: The working copy.
        galleries: The gallery use cases.

    Returns:
        The columns that may be used, the rows and the images.

    Raises:
        HTTPException: 400, the catalog is not valid.
    """
    try:
        return galleries.read_catalog(Path(path))
    except InvalidProduct as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/update-catalog", response_model=OkAnswer, response_model_exclude_unset=True)
def update_catalog(req: UpdateGalleryCatalogRequest, galleries: FromDishka[GalleryService]) -> dict:
    """Writes catalog.csv in the working copy. It is meant to be called before generating the metadata.

    \f

    Args:
        req: The request.
        galleries: The gallery use cases.

    Returns:
        ``ok``.

    Raises:
        HTTPException: 400, what the rows say is not valid.
    """
    try:
        galleries.update_catalog(Path(req.input_dir), req.rows)
    except InvalidProduct as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True}
