"""The Pydantic schemas the API takes for b2share."""
from typing import Optional

from pydantic import BaseModel

from wildintel_publisher.shared.output_mode import OutputMode
from wildintel_publisher.shared.environment import Environment

from wildintel_publisher.shared.answers import ExactAnswer


class B2ShareTestTokenRequest(BaseModel):
    # Blank means "use what's already saved in settings.toml" — see
    # B2ShareService.resolve_token.
    """A token to be tried.\f

    Blank means the one already available (see ``B2ShareService.resolve_token``).
    """
    token: Optional[str] = None
    environment: Optional[Environment] = None


class B2SharePublishRequest(BaseModel):
    """A publication on B2SHARE.\f

    ``mirror_images`` bundles the images in the record (a record takes at most 100 files, so they cannot go one by one); without it ``media.csv`` points to the images of ``hfh_repo_id``.
    """
    input_dir: str
    output_dir: Optional[str] = None
    version: Optional[str] = None
    timeout: Optional[int] = None
    # mirror: downloads the public images and bundles them inside B2SHARE's
    # own camtrapdp.zip (self_contained=True, exactly like Zenodo — B2SHARE
    # caps each record at 100 files, so images can't be uploaded loose).
    # link: doesn't download anything — rewrites media.csv's filePath to
    # hfh_repo_id's HuggingFace Hub URLs (self_contained=False).
    mirror_images: bool = True
    hfh_repo_id: Optional[str] = None
    environment: Optional[Environment] = None
    community_id: Optional[str] = None
    token: Optional[str] = None
    output_mode: OutputMode = "prepared"


class B2ShareSyncPidRequest(BaseModel):
    # The record whose PID/DOI is synced — read from B2SHARE itself.
    """The PID of a record to be written in a dataset of Hugging Face Hub."""
    environment: Environment
    record_id: str
    token: Optional[str] = None
    hfh_repo_id: str
    hfh_token: Optional[str] = None


class B2ShareRecordsRequest(BaseModel):
    """A search of the published records of a token."""
    environment: Environment
    # Blank means "use what's already saved in settings.toml" — see
    # B2ShareService.resolve_token.
    token: Optional[str] = None
    query: Optional[str] = None


class B2ShareCommunityByEnvironment(ExactAnswer):
    """One value for each environment."""

    sandbox: str | None
    production: str | None


class B2ShareTokenByEnvironment(ExactAnswer):
    """One value for each environment."""

    sandbox: bool
    production: bool


class B2ShareConfigAnswer(ExactAnswer):
    """The defaults of the settings, without the token."""
    environment: Environment
    community_id: str | None
    community_id_by_environment: B2ShareCommunityByEnvironment
    output_dir: str
    version: str
    timeout: int
    has_token: bool
    has_token_by_environment: B2ShareTokenByEnvironment


class B2ShareSyncPidAnswer(ExactAnswer):
    """The PID written, and the dataset it was written in."""
    pid: str | None
    repo_url: str
