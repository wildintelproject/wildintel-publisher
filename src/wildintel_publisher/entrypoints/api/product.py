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
    DeepChecksAnswer,
    PublicationChecksAnswer,
    OrganizationAnswer,
    RunSourceChecksRequest,
    SourceCheckAnswer,
)
from wildintel_publisher.modules.publications.domain.ports import PublicationsService
from wildintel_publisher.shared.errors import InvalidProduct, InvalidRequest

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


@router.get("/source-checks", response_model=list[SourceCheckAnswer], response_model_exclude_unset=True)
def source_checks(product_type: str, products: FromDishka[ProductMetadataService]) -> list[dict]:
    """The checks the source step offers for a type of product.

    \f

    Args:
        product_type: The type.
        products: The metadata use cases.

    Returns:
        Them; none for a type without checks.

    Raises:
        HTTPException: 400, the type is not known.
    """
    try:
        return products.source_checks(product_type)
    except InvalidRequest as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/run-source-checks", response_model=DeepChecksAnswer, response_model_exclude_unset=True)
def run_source_checks(
    req: RunSourceChecksRequest, products: FromDishka[ProductMetadataService], publications: FromDishka[PublicationsService],
) -> dict:
    """Runs some checks of the source step over a product.

    \f

    Args:
        req: The request.
        products: The metadata use cases.
        publications: The record of publications.

    Returns:
        The results; there is no report of them to download yet.

    Raises:
        HTTPException: 400.
    """
    try:
        results = products.run_source_checks(req.product_type, Path(req.input_dir), req.checks)
        if req.session_task_id and req.strictness:
            publications.note_checks(req.session_task_id, dict(req.strictness))
    except (InvalidRequest, InvalidProduct, OSError, RuntimeError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"results": results, "report_id": None}


@router.get("/publication-checks", response_model=PublicationChecksAnswer, response_model_exclude_unset=True)
def publication_checks(
    path: str, products: FromDishka[ProductMetadataService], public_urls: bool = False, check_urls: bool = False, sample: int = 20,
) -> dict:
    """What a Camtrap DP must fix before it is published.

    Only an error stops a good publication; a warning is advice. Asking for the addresses goes to the network.

    \f

    Args:
        path: The package.
        products: The metadata use cases.
        public_urls: Whether every public media must already have a public http(s) address.
        check_urls: Whether to ask for a sample of those addresses.
        sample: How many to ask for.

    Returns:
        The count of errors and of warnings, and each.

    Raises:
        HTTPException: 400, it is not a Camtrap DP that can be read.
    """
    try:
        found = products.publication_checks(Path(path), public_urls=public_urls, check_urls=check_urls, sample=max(0, min(sample, 200)))
    except (InvalidProduct, OSError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return {
        "errors": sum(c.severity == "error" for c in found), "warnings": sum(c.severity == "warning" for c in found),
        "checks": [{"severity": c.severity, "code": c.code, "message": c.message} for c in found],
    }
