"""The Pydantic schemas the API takes for gbif."""
from typing import Any, Optional

from pydantic import BaseModel

from wildintel_publisher.shared.environment import Environment

from wildintel_publisher.shared.answers import Answer, ExactAnswer


class GBIFTestCredentialsRequest(BaseModel):
    # Blank means "use what's already saved in settings.toml" — see
    # GBIFService.resolve_credentials.
    username: Optional[str] = None
    password: Optional[str] = None
    environment: Optional[Environment] = None


class GBIFValidateArchiveRequest(BaseModel):
    # See GBIFService.validate_archive — downloads this URL,
    # checks it's a zip, and validates the extracted Camtrap DP against the
    # official schema, catching upfront the exact failure GBIF's own
    # CAMTRAP_DP crawler otherwise hits silently (ABORT, nothing indexed).
    archive_url: str


class GBIFSyncDoiRequest(BaseModel):
    gbif_output_dir: str
    hfh_output_dir: str
    hfh_repo_id: str
    hfh_token: Optional[str] = None


class GBIFOrganizationDatasetsRequest(BaseModel):
    """See GBIFService.search_organization_datasets — GBIFPublishForm's
    own "search existing datasets" button, so the user can pick a
    dataset_key instead of typing/tracking a UUID by hand."""
    organization_key: str
    environment: Environment


class GBIFConfigAnswer(ExactAnswer):
    environment: str
    publishing_organization_key: str | None
    installation_key: str | None
    keys_by_environment: dict[str, dict[str, str | None]]
    registry_language: str
    output_dir: str
    has_credentials: bool
    has_credentials_by_environment: dict[str, bool]


class GBIFInstallationAnswer(Answer):
    title: Any = None
    key: Any = None


class GBIFSyncDoiAnswer(ExactAnswer):
    doi: str | None
    repo_url: str
