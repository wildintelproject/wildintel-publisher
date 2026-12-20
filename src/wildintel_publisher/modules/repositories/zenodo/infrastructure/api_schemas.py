"""The Pydantic schemas the API takes for zenodo."""
from typing import Optional

from pydantic import BaseModel

from wildintel_publisher.shared.output_mode import OutputMode
from wildintel_publisher.shared.environment import Environment

from wildintel_publisher.shared.answers import ExactAnswer


class ZenodoTestTokenRequest(BaseModel):
    # Blank means "use what's already saved in settings.toml" — see
    # ZenodoService.resolve_token.
    """A token to be tried.\f

    Blank means the one already available (see ``ZenodoService.resolve_token``).
    """
    token: Optional[str] = None
    environment: Optional[Environment] = None


class ZenodoPublishRequest(BaseModel):
    """A publication on Zenodo.\f

    ``mirror_images`` bundles the images in the record; without it ``media.csv`` points to the images of ``hfh_repo_id``.
    """
    input_dir: str
    output_dir: Optional[str] = None
    version: Optional[str] = None
    timeout: Optional[int] = None
    # mirror: downloads the public images and bundles them inside Zenodo's
    # own camtrapdp.zip (self_contained=True). link: doesn't download
    # anything — rewrites media.csv's filePath to hfh_repo_id's HuggingFace
    # Hub URLs (self_contained=False). Mirrors the same two-mode choice as
    # HFH's own mirror_images.
    mirror_images: bool = True
    hfh_repo_id: Optional[str] = None
    environment: Optional[Environment] = None
    communities: Optional[str] = None
    token: Optional[str] = None
    output_mode: OutputMode = "prepared"


class ZenodoSyncDoiRequest(BaseModel):
    # The deposition whose DOI is synced — read from Zenodo itself, so no
    # local output folder is needed.
    """The DOI of a deposition to be written in a dataset of Hugging Face Hub."""
    environment: Environment
    deposition_id: int
    # Blank means "use what's saved in settings.toml".
    token: Optional[str] = None
    hfh_repo_id: str
    hfh_token: Optional[str] = None


class ZenodoDepositionsRequest(BaseModel):
    """A search of the published depositions of a token."""
    environment: Environment
    # Blank means "use what's already saved in settings.toml" — see
    # ZenodoService.resolve_token.
    token: Optional[str] = None
    query: Optional[str] = None


class ZenodoCommunitiesByEnvironment(ExactAnswer):
    """One value for each environment."""

    sandbox: str | None
    production: str | None


class ZenodoTokenByEnvironment(ExactAnswer):
    """One value for each environment."""

    sandbox: bool
    production: bool


class ZenodoConfigAnswer(ExactAnswer):
    """The defaults of the settings, without the token."""
    environment: Environment
    communities: str | None
    communities_by_environment: ZenodoCommunitiesByEnvironment
    output_dir: str
    version: str
    timeout: int
    has_token: bool
    has_token_by_environment: ZenodoTokenByEnvironment


class ZenodoSyncDoiAnswer(ExactAnswer):
    """The DOI written, and the dataset it was written in."""
    doi: str | None
    repo_url: str
