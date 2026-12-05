"""The Pydantic schemas the API takes for sources."""
from typing import Any, Optional

from pydantic import BaseModel, Field, HttpUrl

from wildintel_publisher.shared.answers import Answer, ExactAnswer


class TrapperCredentials(BaseModel):
    # All optional: a blank field means "use what's already saved in
    # settings.toml" — see TrapperService.resolve_credentials.
    """A connection to Trapper; a blank field takes the saved one."""
    url: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None


class ClassificationProjectsRequest(TrapperCredentials):
    """The classification projects of a research project are asked for."""
    research_project_pk: int


class DeploymentsRequest(TrapperCredentials):
    """The deployments of a classification project are asked for."""
    classification_project_pk: int


class DownloadRequest(TrapperCredentials):
    """A package of Trapper to fetch."""
    project_id: int
    deployment_id: str
    clear_cache: bool = False
    # Whether the generated package includes event-level (aggregated)
    # observations, in addition to the media-level ones — Trapper's own API
    # defaults this to false; wildintel-publisher defaults it to true
    # instead (see modules.sources.fetch_camtrapdp_package).
    include_events: bool = True


class SoftwareCloneRequest(BaseModel):
    """A repository to clone."""
    url: str
    # If true, discards any previously cloned copy at the derived
    # destination and re-clones from scratch (see modules.sources git_source.
    # clone_repository) — same "clear_cache" contract DownloadRequest's own
    # flag has for Trapper.
    clear_cache: bool = False


class CamtrapDPArchiveFetchRequest(BaseModel):
    """A zip with a Camtrap DP to fetch."""
    url: str
    # If true, discards any previously fetched extraction at the derived
    # destination and re-fetches from scratch (see CamtrapSourceService.
    # fetch_camtrap_dp_archive) — same "clear_cache" contract as Trapper's/
    # software's own source-fetching requests.
    clear_cache: bool = False


class TrapperConfigAnswer(ExactAnswer):
    """The saved connection to Trapper."""
    base_url: str | None
    user_name: str | None
    has_password: bool


class TrapperConnectionAnswer(ExactAnswer):
    """A connection that works."""
    ok: bool
    research_projects_count: int


class ResearchProjectAnswer(Answer):
    """A research project."""
    pk: int
    name: str | None = None
    acronym: str | None = None


class ClassificationProjectAnswer(Answer):
    """A classification project."""
    pk: int
    name: str | None = None
    is_active: bool | None = None


class DeploymentAnswer(Answer):
    """A deployment."""
    pk: int
    deployment_id: str | None = None
    location_id: Any = None


class ResearchProjectsAnswer(ExactAnswer):
    """The research projects."""
    results: list[ResearchProjectAnswer]


class ClassificationProjectsAnswer(ExactAnswer):
    """The classification projects."""
    results: list[ClassificationProjectAnswer]


class DeploymentsAnswer(ExactAnswer):
    """The deployments."""
    results: list[DeploymentAnswer]


class AgoutiCredentials(BaseModel):
    # Blank: what is saved. The saved key is only used with the saved address.
    """A connection to Agouti; blank takes the saved one."""
    base_url: Optional[HttpUrl] = None
    api_key: Optional[str] = None


class AgoutiDownloadRequest(AgoutiCredentials):
    """A project of Agouti to fetch."""
    project_id: str = Field(min_length=1, pattern=r"^[0-9A-Za-z_-]+$")
    clear_cache: bool = False


class AgoutiConfigAnswer(ExactAnswer):
    """The saved connection to Agouti."""
    base_url: str
    has_api_key: bool


class AgoutiProjectAnswer(ExactAnswer):
    """A project of Agouti."""
    id: str
    name: str


class AgoutiProjectsAnswer(ExactAnswer):
    """The projects of the key's user."""
    results: list[AgoutiProjectAnswer]
