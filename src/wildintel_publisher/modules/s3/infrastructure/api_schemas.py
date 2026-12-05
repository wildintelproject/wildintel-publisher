"""The Pydantic schemas the API takes for s3."""
from typing import Optional

from pydantic import BaseModel

from wildintel_publisher.shared.answers import Answer, ExactAnswer


class S3TestConnectionRequest(BaseModel):
    # Blank credentials mean "the ones saved for remote_id" (or, failing
    # that, the S3_ACCESS_KEY/S3_SECRET_KEY environment variables) — see
    # modules.s3.domain.objects.resolve_credentials. Lets the settings page test a
    # remote's form before it's saved.
    remote_id: Optional[str] = None
    endpoint_url: Optional[str] = None
    region: Optional[str] = None
    bucket: Optional[str] = None
    access_key: Optional[str] = None
    secret_key: Optional[str] = None
    verify_ssl: Optional[bool] = None


class S3UploadRequest(BaseModel):
    """Starts the image download+upload step (see
    S3Service.start_upload) against input_dir — the wizard
    sends it right after the metadata step has been applied, before the user
    chooses where to publish. The connection is the saved remote remote_id
    (settings page); retries follow S3Settings.retry_attempts/
    retry_wait_seconds."""
    input_dir: str
    remote_id: str
    # Where media.csv's locally-referenced (non-URL) filePath entries live,
    # when that isn't input_dir itself — a local Camtrap DP source, where
    # input_dir is only a working copy of the core files (same meaning as
    # PublishAllRequest.media_dir). None for every other source type.
    media_dir: Optional[str] = None
    # Downloads/hashes/rewrites for real, but uploads nothing — the status's
    # "log" lists each file and the object key it would get.
    dry_run: bool = False


class S3RemoteAnswer(ExactAnswer):
    id: str
    name: str
    endpoint_url: str | None
    region: str | None
    bucket: str | None
    prefix: str | None
    public_base_url: str | None
    verify_ssl: bool
    has_access_key: bool
    has_secret_key: bool


class S3ConfigAnswer(ExactAnswer):
    remotes: list[S3RemoteAnswer]


class S3ConnectionAnswer(ExactAnswer):
    ok: bool


class S3TaskAnswer(ExactAnswer):
    task_id: str


class S3UploadStatusAnswer(Answer):
    """The counts grow as the upload goes; what its end adds is passed on."""

    status: str
    stage: str
    error: str | None = None
    downloaded_images: int | None = None
    uploaded: int | None = None
    total: int | None = None
    rewritten: int | None = None
    log: list | None = None
    dry_run: bool | None = None
