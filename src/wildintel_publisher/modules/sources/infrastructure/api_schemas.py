"""The Pydantic schemas the API takes for sources."""
from typing import Any, Optional

from pydantic import BaseModel, Field, HttpUrl

from wildintel_publisher.shared.answers import Answer, ExactAnswer


class TrapperCredentials(BaseModel):
    # All optional: a blank field means "use what's already saved in
    # settings.toml" — see TrapperService.resolve_credentials.
    url: Optional[str] = None
    username: Optional[str] = None
    password: Optional[str] = None


class ClassificationProjectsRequest(TrapperCredentials):
    research_project_pk: int


class DeploymentsRequest(TrapperCredentials):
    classification_project_pk: int


class DownloadRequest(TrapperCredentials):
    project_id: int
    deployment_id: str
    clear_cache: bool = False
    # Whether the generated package includes event-level (aggregated)
    # observations, in addition to the media-level ones — Trapper's own API
    # defaults this to false; wildintel-publisher defaults it to true
    # instead (see modules.sources.fetch_camtrapdp_package).
    include_events: bool = True


class SoftwareCloneRequest(BaseModel):
    url: str
    # If true, discards any previously cloned copy at the derived
    # destination and re-clones from scratch (see modules.sources git_source.
    # clone_repository) — same "clear_cache" contract DownloadRequest's own
    # flag has for Trapper.
    clear_cache: bool = False


class CamtrapDPArchiveFetchRequest(BaseModel):
    url: str
    # If true, discards any previously fetched extraction at the derived
    # destination and re-fetches from scratch (see CamtrapSourceService.
    # fetch_camtrap_dp_archive) — same "clear_cache" contract as Trapper's/
    # software's own source-fetching requests.
    clear_cache: bool = False


class TrapperConfigAnswer(ExactAnswer):
    base_url: str | None
    user_name: str | None
    has_password: bool


class TrapperConnectionAnswer(ExactAnswer):
    ok: bool
    research_projects_count: int


class ResearchProjectAnswer(Answer):
    pk: int
    name: str | None = None
    acronym: str | None = None


class ClassificationProjectAnswer(Answer):
    pk: int
    name: str | None = None
    is_active: bool | None = None


class DeploymentAnswer(Answer):
    pk: int
    deployment_id: str | None = None
    location_id: Any = None


class ResearchProjectsAnswer(ExactAnswer):
    results: list[ResearchProjectAnswer]


class ClassificationProjectsAnswer(ExactAnswer):
    results: list[ClassificationProjectAnswer]


class DeploymentsAnswer(ExactAnswer):
    results: list[DeploymentAnswer]


class AgoutiCredentials(BaseModel):
    # Blank: what is saved. The saved key is only used with the saved address.
    base_url: Optional[HttpUrl] = None
    api_key: Optional[str] = None


class AgoutiDownloadRequest(AgoutiCredentials):
    project_id: str = Field(min_length=1, pattern=r"^[0-9A-Za-z_-]+$")
    clear_cache: bool = False


class AgoutiConfigAnswer(ExactAnswer):
    base_url: str
    has_api_key: bool


class AgoutiProjectAnswer(ExactAnswer):
    id: str
    name: str


class AgoutiProjectsAnswer(ExactAnswer):
    results: list[AgoutiProjectAnswer]
