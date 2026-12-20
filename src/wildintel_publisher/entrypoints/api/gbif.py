"""FastAPI router — GBIF Registry registration.

No server-side session: every endpoint resolves credentials fresh per call,
falling back to settings.toml (see GBIFService). Unlike HFH/
Zenodo/B2SHARE there's no /publish endpoint here — GBIF never uploads
anything of its own, so registering a dataset only ever happens as part of
a multi-repo publish (see PublishingService and api/publish.py),
not standalone."""
import logging
from pathlib import Path

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException

from wildintel_publisher.modules.repositories.hfh.domain.ports import HFHService
from wildintel_publisher.modules.repositories.gbif.infrastructure.api_schemas import (
    GBIFOrganizationDatasetsRequest,
    GBIFSyncDoiRequest,
    GBIFTestCredentialsRequest,
    GBIFValidateArchiveRequest,
)
from wildintel_publisher.modules.repositories.gbif.domain.ports import GBIFService
from wildintel_publisher.modules.repositories.gbif.infrastructure.api_schemas import (
    GBIFConfigAnswer,
    GBIFInstallationAnswer,
    GBIFSyncDoiAnswer,
)
from wildintel_publisher.shared.answers import (
    OkAnswer,
    PublishedItemAnswer,
)

router = APIRouter(prefix="/api/gbif", tags=["gbif"], route_class=DishkaSyncRoute)
logger = logging.getLogger(__name__)


@router.get("/config", response_model=GBIFConfigAnswer, response_model_exclude_unset=True)
def get_config(gbif: FromDishka[GBIFService]) -> dict:
    """Current GBIF defaults from settings.toml (no credential values).\f

    Args:
        gbif: The module.

    Returns:
        See ``GBIFService.connection_defaults``.
    """
    return gbif.connection_defaults()


@router.post("/test-credentials", response_model=OkAnswer, response_model_exclude_unset=True)
def test_credentials(req: GBIFTestCredentialsRequest, gbif: FromDishka[GBIFService]) -> dict:
    """Verify GBIF Registry API credentials, and save them (with
    environment, if given) to settings.toml once verified — so they don't
    need to be retyped.\f

    Args:
        req: The credentials.
        gbif: The module.

    Returns:
        ``ok``.

    Raises:
        HTTPException: 400 if missing, 401 if rejected, 502 for anything else.
    """
    try:
        username, password = gbif.resolve_credentials(req.username, req.password, req.environment)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    environment = req.environment or gbif.connection_defaults()["environment"]
    try:
        result = gbif.test_credentials(username, password, environment)
    except ValueError as exc:
        logger.warning("GBIF test-credentials failed: %s", exc)
        raise HTTPException(401, str(exc)) from exc
    except Exception as exc:
        logger.warning("GBIF test-credentials failed with an unexpected error: %s", exc)
        raise HTTPException(502, f"Could not verify the GBIF credentials: {exc}") from exc

    gbif.save_config(req.environment, None, None, None, req.username, req.password)
    return result


@router.post("/validate-archive", response_model=OkAnswer, response_model_exclude_unset=True)
def validate_archive(req: GBIFValidateArchiveRequest, gbif: FromDishka[GBIFService]) -> dict:
    """Downloads req.archive_url, checks it's a zip, and validates the
    extracted Camtrap DP against the official schema — catches upfront the
    exact failure GBIF's own CAMTRAP_DP crawler otherwise hits silently (a
    crawl that finishes with no records and no visible error) when the URL
    doesn't point to a real archive.\f

    Args:
        req: The address.
        gbif: The module.

    Returns:
        ``ok``.

    Raises:
        HTTPException: 400 if it is not what GBIF can crawl.
    """
    try:
        return gbif.validate_archive(req.archive_url)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.get("/installations", response_model=list[GBIFInstallationAnswer], response_model_exclude_unset=True)
def installations(gbif: FromDishka[GBIFService]) -> list[dict]:
    """wildintel_publisher.web.settings.toml's own GBIF.installations, offered as the selectable
    options for GBIFPublishForm's own "Installation UUID" dropdown.\f

    Args:
        gbif: The module.

    Returns:
        The installations.
    """
    return gbif.list_installations()


@router.post("/organization-datasets", response_model=list[PublishedItemAnswer], response_model_exclude_unset=True)
def organization_datasets(req: GBIFOrganizationDatasetsRequest, gbif: FromDishka[GBIFService]) -> list[dict]:
    """Datasets already published by req.organization_key on req.environment
    (sandbox/production) — GBIFPublishForm's own "search existing datasets"
    button, so the user can pick a dataset_key from a list instead of
    typing/tracking a UUID by hand. A public GBIF Registry read — no
    credentials involved.\f

    Args:
        req: The organization.
        gbif: The module.

    Returns:
        The datasets.

    Raises:
        HTTPException: 400 if they cannot be listed.
    """
    try:
        return gbif.search_organization_datasets(req.organization_key, req.environment)
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc


@router.post("/sync-doi", response_model=GBIFSyncDoiAnswer, response_model_exclude_unset=True)
def sync_doi(req: GBIFSyncDoiRequest, gbif: FromDishka[GBIFService], hfh: FromDishka[HFHService]) -> dict:
    """Reflects the DOI GBIF assigned to the dataset (if any) in the HFH
    export's CITATION.cff, and re-uploads it (plus checksums-sha256.txt) to
    the given HuggingFace Hub repo.\f

    Args:
        req: The registration and the dataset.
        gbif: The module.
        hfh: Hugging Face Hub, for its token.

    Returns:
        ``doi`` and ``repo_url``.

    Raises:
        HTTPException: 400 without a token or with nothing to sync.
    """
    try:
        hfh_token = hfh.resolve_token(req.hfh_token)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    try:
        return gbif.publish_doi_to_hfh(
            gbif_output_dir=Path(req.gbif_output_dir),
            hfh_output_dir=Path(req.hfh_output_dir),
            hfh_repo_id=req.hfh_repo_id,
            hfh_token=hfh_token,
        )
    except RuntimeError as exc:
        raise HTTPException(400, str(exc)) from exc
