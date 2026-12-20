"""FastAPI router — settings shared by every product type (Camtrap DP,
YOLO...), independent of how the product was obtained."""
from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter

from wildintel_publisher.modules.settings.domain.ports import SettingsService
from wildintel_publisher.modules.products.infrastructure.api_schemas import (
    AuthorAnswer,
    OrganizationAnswer,
)

router = APIRouter(prefix="/api/product", tags=["product"], route_class=DishkaSyncRoute)


@router.get("/organizations", response_model=list[OrganizationAnswer], response_model_exclude_unset=True)
def organizations(settings: FromDishka[SettingsService]) -> list[dict]:
    """The organisations of the settings, to choose publisher, rights holder and GBIF's publisher from.

    \f

    Args:
        settings: The settings.

    Returns:
        Them.
    """
    return [org.model_dump() for org in settings.load().PRODUCT.organizations]


@router.get("/authors", response_model=list[AuthorAnswer], response_model_exclude_unset=True)
def authors(settings: FromDishka[SettingsService]) -> list[dict]:
    """The authors of the settings, to add to a product.

    \f

    Args:
        settings: The settings.

    Returns:
        Them.
    """
    return [author.model_dump() for author in settings.load().PRODUCT.authors]
