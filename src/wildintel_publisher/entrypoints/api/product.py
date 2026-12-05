"""FastAPI router — settings shared by every product type (Camtrap DP,
YOLO...), independent of how the product was obtained."""
from fastapi import APIRouter

from wildintel_publisher.entrypoints.config import load_settings
from wildintel_publisher.modules.products.infrastructure.api_schemas import (
    AuthorAnswer,
    OrganizationAnswer,
)

router = APIRouter(prefix="/api/product", tags=["product"])


@router.get("/organizations", response_model=list[OrganizationAnswer], response_model_exclude_unset=True)
def organizations() -> list[dict]:
    """The organisations of the settings, to choose publisher, rights holder and GBIF's publisher from.

    \f

    Returns:
        Them.
    """
    return [org.model_dump() for org in load_settings().PRODUCT.organizations]


@router.get("/authors", response_model=list[AuthorAnswer], response_model_exclude_unset=True)
def authors() -> list[dict]:
    """The authors of the settings, to add to a product.

    \f

    Returns:
        Them.
    """
    return [author.model_dump() for author in load_settings().PRODUCT.authors]
