"""FastAPI router — settings shared by every product type (Camtrap DP,
YOLO...), independent of how the product was obtained."""
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.products.domain.completeness import summarize
from wildintel_publisher.modules.products.domain.ports import ProductMetadataService
from wildintel_publisher.modules.settings.domain.ports import SettingsService
from wildintel_publisher.modules.products.infrastructure.api_schemas import (
    AuthorAnswer,
    CompletenessAnswer,
    OrganizationAnswer,
)
from wildintel_publisher.shared.errors import InvalidProduct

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


@router.get("/completeness", response_model=CompletenessAnswer, response_model_exclude_unset=True)
def completeness(path: str, product_type: str, products: FromDishka[ProductMetadataService]) -> dict:
    """How complete the description of a product is at the three levels, and what it lacks.

    Only the required level has to be met to publish; the others are advice. A type without checks answers none.

    \f

    Args:
        path: The working copy of the product.
        product_type: Its type.
        products: The metadata use cases.

    Returns:
        The levels with how many checks they meet, and every check.

    Raises:
        HTTPException: 400, the product cannot be read.
    """
    try:
        findings = products.completeness(product_type, Path(path))
    except (InvalidProduct, RuntimeError, OSError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return {
        "levels": [{"level": level.value, "met": met, "total": total} for level, (met, total) in summarize(findings).items()],
        "findings": [{"level": f.level.value, "key": f.key, "label": f.label, "present": f.present} for f in findings],
    }
