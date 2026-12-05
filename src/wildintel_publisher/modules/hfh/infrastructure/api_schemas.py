"""The Pydantic schemas the API takes for hfh."""
from typing import Optional

from pydantic import BaseModel

from wildintel_publisher.shared.output_mode import OutputMode

from wildintel_publisher.shared.answers import ExactAnswer


class HFHTestTokenRequest(BaseModel):
    # Blank means "use what's already saved in settings.toml" — see
    # HFHService.resolve_token.
    repo_id: Optional[str] = None
    token: Optional[str] = None
    # If given together with repo_id, checks upfront whether this version
    # was already published there (see HFHService.test_token) —
    # just a heads-up, publishing still enforces it for real.
    version: Optional[str] = None


class HFHPublishRequest(BaseModel):
    input_dir: str
    output_dir: Optional[str] = None
    version: Optional[str] = None
    timeout: Optional[int] = None
    repo_id: Optional[str] = None
    private: bool = True
    token: Optional[str] = None
    # mirror (default): downloads/uploads the images and rewrites media.csv's
    # filePath to point to them. link: leaves media.csv untouched.
    mirror_images: bool = True
    output_mode: OutputMode = "prepared"


class HFHConfigAnswer(ExactAnswer):
    username: str | None
    output_dir: str
    version: str
    timeout: int
    has_token: bool


class HFHRepoExistsAnswer(ExactAnswer):
    exists: bool


class HFHTokenAnswer(ExactAnswer):
    ok: bool
    username: str | None
    version_conflict: bool
