"""The Pydantic schemas the API takes for hfh."""
from typing import Optional

from pydantic import BaseModel

from wildintel_publisher.modules.products.domain.envelope import ProductType
from wildintel_publisher.shared.output_mode import OutputMode

from wildintel_publisher.shared.answers import ExactAnswer


class HFHTestTokenRequest(BaseModel):
    # Blank means "use what's already saved in settings.toml" — see
    # HFHService.resolve_token.
    """A token to be tried.\f

    A blank token means the one already available (see ``HFHService.resolve_token``). With ``repo_id`` and ``version``, whether that version is already published is checked too.
    """
    repo_id: Optional[str] = None
    token: Optional[str] = None
    # If given together with repo_id, checks upfront whether this version
    # was already published there (see HFHService.test_token) —
    # just a heads-up, publishing still enforces it for real.
    version: Optional[str] = None
    # An AI model is looked for among the repositories of models.
    product_type: Optional[ProductType] = None


class HFHPublishRequest(BaseModel):
    """A publication on Hugging Face Hub.\f

    ``mirror_images`` downloads and uploads the images and points ``media.csv`` to them; without it ``media.csv`` is left as it is.
    """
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
    """The defaults of the settings, without the token."""
    username: str | None
    output_dir: str
    version: str
    timeout: int
    has_token: bool


class HFHRepoExistsAnswer(ExactAnswer):
    """Whether a dataset exists."""
    exists: bool


class HFHTokenAnswer(ExactAnswer):
    """The result of trying a token."""
    ok: bool
    username: str | None
    version_conflict: bool
