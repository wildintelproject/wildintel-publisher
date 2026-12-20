"""The Pydantic schemas the API takes for gbif."""
from typing import Any, Optional

from pydantic import BaseModel

from wildintel_publisher.shared.environment import Environment

from wildintel_publisher.shared.answers import Answer, ExactAnswer


class GBIFTestCredentialsRequest(BaseModel):
    # Blank means "use what's already saved in settings.toml" — see
    # GBIFService.resolve_credentials.
    """Credentials to be tried.\f

    Blank means those already available (see ``GBIFService.resolve_credentials``).
    """
    username: Optional[str] = None
    password: Optional[str] = None
    environment: Optional[Environment] = None


class GBIFValidateArchiveRequest(BaseModel):
    # See GBIFService.validate_archive — downloads this URL,
    # checks it's a zip, and validates the extracted Camtrap DP against the
    # official schema, catching upfront the exact failure GBIF's own
    # CAMTRAP_DP crawler otherwise hits silently (ABORT, nothing indexed).
    """An archive to be checked.\f

    See ``GBIFService.validate_archive``.
    """
    archive_url: str


class GBIFSyncDoiRequest(BaseModel):
    """The DOI of a registration to be written in a dataset of Hugging Face Hub."""
    gbif_output_dir: str
    hfh_output_dir: str
    hfh_repo_id: str
    hfh_token: Optional[str] = None


class GBIFOrganizationDatasetsRequest(BaseModel):
    """See GBIFService.search_organization_datasets — GBIFPublishForm's own "search existing datasets" button, so
    the user can pick a dataset_key instead of typing/tracking a UUID by hand.
    """
    organization_key: str
    environment: Environment


class GBIFKeysAnswer(ExactAnswer):
    """The keys saved for one environment."""

    publishing_organization_key: str | None
    installation_key: str | None


class GBIFKeysByEnvironment(ExactAnswer):
    """One value for each environment."""

    sandbox: GBIFKeysAnswer
    production: GBIFKeysAnswer


class GBIFCredentialsByEnvironment(ExactAnswer):
    """One value for each environment."""

    sandbox: bool
    production: bool


class GBIFConfigAnswer(ExactAnswer):
    """The defaults of the settings, without the credentials."""
    environment: Environment
    publishing_organization_key: str | None
    installation_key: str | None
    keys_by_environment: GBIFKeysByEnvironment
    registry_language: str
    output_dir: str
    has_credentials: bool
    has_credentials_by_environment: GBIFCredentialsByEnvironment


class GBIFInstallationAnswer(Answer):
    """A saved installation."""
    title: Any = None
    key: Any = None


class GBIFSyncDoiAnswer(ExactAnswer):
    """The DOI written, and the dataset it was written in."""
    doi: str | None
    repo_url: str
