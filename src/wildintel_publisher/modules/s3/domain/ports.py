"""The contract of the S3 image hosting, and what it needs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from wildintel_publisher.modules.s3.domain.objects import Connection, Remote

Progress = Callable[[dict[str, Any]], None]


@dataclass(frozen=True)
class Retries:
    attempts: int
    wait_seconds: float
    download_workers: int


class S3Service(ABC):
    @abstractmethod
    def list_remotes(self) -> list[dict]:
        """The saved remotes, never with their keys: only whether each one is there."""

    @abstractmethod
    def get_remote(self, remote_id: str) -> Remote:
        """Raises ValueError if no saved remote has that id."""

    @abstractmethod
    def test_connection(
        self, *, remote_id: str | None = None, access_key: str | None = None, secret_key: str | None = None,
        bucket: str | None = None, endpoint_url: str | None = None, region: str | None = None,
        verify_ssl: bool | None = None,
    ) -> dict:
        """Checks a bucket and its keys; what is not given is taken from the saved remote. Raises ValueError for a missing
        bucket or key, access denied or no such bucket; RuntimeError for anything else."""

    @abstractmethod
    def remote_upload_config(self, remote_id: str) -> dict[str, Any]:
        """What `run_upload` needs to reach a saved remote, keys included: server side only."""

    @abstractmethod
    def run_upload(
        self, *, input_dir: Path, dry_run: bool = False, media_dir: Path | None = None,
        endpoint_url: str | None = None, region: str | None = None, bucket: str | None = None,
        prefix: str | None = None, public_base_url: str | None = None,
        access_key: str | None = None, secret_key: str | None = None, verify_ssl: bool | None = None,
        progress: Optional[Progress] = None,
    ) -> dict[str, Any]:
        """Brings the public images of a package, uploads them and sets their public URL in media.csv."""

    @abstractmethod
    def start_upload(self, *, input_dir: Path, media_dir: Path | None = None, config: dict[str, Any]) -> str:
        """`run_upload` in the background (needs a running event loop); returns the id of the task."""

    @abstractmethod
    def upload_status(self, task_id: str) -> dict[str, Any] | None:
        """The state of an upload task, or None."""


class S3Config(ABC):
    @abstractmethod
    def remotes(self) -> list[Remote]: ...

    @abstractmethod
    def retries(self) -> Retries: ...

    @abstractmethod
    def environment_credentials(self) -> tuple[str | None, str | None]: ...


class ObjectStore(ABC):
    @abstractmethod
    def check_bucket(self, connection: Connection) -> None:
        """Raises ValueError (denied, no such bucket) or RuntimeError (anything else)."""

    @abstractmethod
    def uploader(self, connection: Connection, retries: Retries) -> Callable[[Path, str], None]:
        """upload(path, key) to that bucket, retrying what is transient."""
