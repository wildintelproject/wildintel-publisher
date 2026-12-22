"""The contract of the S3 image hosting, and what it needs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional

from wildintel_publisher.modules.s3.domain.objects import Connection, Remote
from wildintel_publisher.shared.documents import Document

Progress = Callable[[dict[str, Any]], None]


@dataclass(frozen=True)
class Retries:
    """How an upload retries, and how many images are brought at once.

    Attributes:
        attempts: How many times each image is tried.
        wait_seconds: The wait before another try, which grows exponentially.
        download_workers: How many images are downloaded at the same time.

    Examples:
        >>> Retries(attempts=3, wait_seconds=2.0, download_workers=8).attempts
        3
    """
    attempts: int
    wait_seconds: float
    download_workers: int


class S3Service(ABC):
    """The contract of the module: the saved remotes, and the upload of the public images of a package to one."""
    @abstractmethod
    def list_remotes(self) -> list[Document]:
        """The saved remotes, never with their keys.

        Returns:
            One dict for each remote: ``id``, ``name``, ``endpoint_url``, ``region``, ``bucket``, ``prefix``, ``public_base_url``,
            ``verify_ssl``, ``has_access_key`` and ``has_secret_key`` (saved in the remote or in the environment).

        Example::

            [r["name"] for r in s3.list_remotes()]
        """

    @abstractmethod
    def get_remote(self, remote_id: str) -> Remote:
        """A saved remote, keys included.

        Args:
            remote_id: Its id.

        Returns:
            The remote.

        Raises:
            InvalidValue: No saved remote has that id.

        Example::

            s3.get_remote("r1").bucket
        """

    @abstractmethod
    def test_connection(
        self, *, remote_id: str | None = None, access_key: str | None = None, secret_key: str | None = None,
        bucket: str | None = None, endpoint_url: str | None = None, region: str | None = None,
        verify_ssl: bool | None = None,
    ) -> Document:
        """Checks a bucket and its keys, saving nothing.

        What is not given is taken from the saved remote. An id of no saved remote is ignored: it is one being created.

        Args:
            remote_id: The saved remote to fill the blanks from.
            access_key: The access key.
            secret_key: The secret key.
            bucket: The name of the bucket.
            endpoint_url: The address of the service.
            region: The region.
            verify_ssl: Whether the certificate is checked.

        Returns:
            ``{"ok": True}``.

        Raises:
            MissingCredentials: A key is missing.
            InvalidValue: There is no bucket, or it does not exist.
            BadCredentials: Access to the bucket is denied.
            RepositoryError: The endpoint cannot be reached or answers something else.

        Example::

            s3.test_connection(remote_id="r1")
        """

    @abstractmethod
    def remote_upload_config(self, remote_id: str, kind: str | None = None) -> Document:
        """What ``run_upload`` or ``publish_archive`` needs to reach a saved remote, keys included: for the server side only.

        Args:
            remote_id: The id of the remote.
            kind: The kind the remote must be, ``images`` or ``archives``: the bucket of the images is never the one of the archives.

        Returns:
            ``endpoint_url``, ``region``, ``bucket``, ``prefix``, ``public_base_url``, ``access_key``, ``secret_key`` and
            ``verify_ssl``.

        Raises:
            InvalidValue: No saved remote has that id, or it is not of that kind.
            MissingCredentials: The remote has no keys, nor has the environment.

        Example::

            s3.run_upload(input_dir=package, **s3.remote_upload_config("r1", "images"))
        """

    @abstractmethod
    def run_upload(
        self, *, input_dir: Path, dry_run: bool = False, media_dir: Path | None = None,
        endpoint_url: str | None = None, region: str | None = None, bucket: str | None = None,
        prefix: str | None = None, public_base_url: str | None = None,
        access_key: str | None = None, secret_key: str | None = None, verify_ssl: bool | None = None,
        progress: Optional[Progress] = None,
    ) -> Document:
        """Brings the public images of a package, uploads them and sets their public URL in media.csv.

        Args:
            input_dir: The folder of the package.
            dry_run: Upload nothing, and leave media.csv as it is.
            media_dir: Where the relative paths of media.csv are read from, when that is not ``input_dir`` (a local source, whose
                images stayed in the folder of the user).
            endpoint_url: The address of the service; None for AWS S3.
            region: The region.
            bucket: The name of the bucket.
            prefix: The folder of the bucket.
            public_base_url: Where the objects are read from, if not the bucket itself.
            access_key: The access key; that of the environment if None.
            secret_key: The secret key; that of the environment if None.
            verify_ssl: Whether the certificate is checked; True if None.
            progress: Told partial dicts, to be merged into the status the caller keeps.

        Returns:
            ``downloaded_images``, ``uploaded`` and ``rewritten``.

        Raises:
            InvalidValue: There is no bucket, or no public image could be fetched.
            MissingCredentials: A key is missing (checked in a dry run too).

        Example::

            s3.run_upload(input_dir=package, bucket="public", access_key=key, secret_key=secret, dry_run=True)
        """

    @abstractmethod
    def publish_archive(
        self, *, input_dir: Path, dry_run: bool = False,
        endpoint_url: str | None = None, region: str | None = None, bucket: str | None = None,
        prefix: str | None = None, public_base_url: str | None = None,
        access_key: str | None = None, secret_key: str | None = None, verify_ssl: bool | None = None,
    ) -> Document:
        """Hosts the zip that GBIF reads: builds it from the package and puts it in a bucket, where it is never overwritten.

        The key is ``<prefix>/<name>/<version>/camtrapdp-remote.zip``, with the name and the version of ``datapackage.json``, so
        the address of a version does not change once it is registered. The package must already have its images hosted:
        every public ``filePath`` must be a public ``http(s)`` address, or nothing is uploaded.

        Args:
            input_dir: The folder of the package.
            dry_run: Build and check everything, upload nothing.
            endpoint_url: The address of the service; None for AWS S3.
            region: The region.
            bucket: The name of the bucket.
            prefix: The folder of the bucket.
            public_base_url: Where the objects are read from, if not the bucket itself.
            access_key: The access key; that of the environment if None.
            secret_key: The secret key; that of the environment if None.
            verify_ssl: Whether the certificate is checked; True if None.

        Returns:
            ``url`` (what to give GBIF as the archive), ``bucket``, ``key``, ``name``, ``version``, ``uploaded``, ``already_there``
            and ``warnings``.

        Raises:
            InvalidValue: There is no bucket, the package has no name or version, or the zip would be refused or dropped by GBIF
                (what is wrong is said).
            MissingCredentials: A key is missing (checked in a dry run too).
            AlreadyPublished: That version is in the bucket already.

        Example::

            s3.publish_archive(input_dir=package, **s3.remote_upload_config("archives"))["url"]
        """

    @abstractmethod
    def start_upload(self, *, input_dir: Path, media_dir: Path | None = None, config: Document) -> str:
        """``run_upload`` in the background; needs a running event loop.

        What fails after it starts, a missing bucket or key included, shows as status ``"error"``. It is safe to start again for
        the same folder: an object with the same key is simply written again.

        Args:
            input_dir: The folder of the package.
            media_dir: As in ``run_upload``.
            config: The other arguments of ``run_upload``.

        Returns:
            The id of the task.

        Raises:
            InvalidRequest: ``input_dir`` has no media.csv.

        Example::

            task_id = s3.start_upload(input_dir=package, config=s3.remote_upload_config("r1"))
        """

    @abstractmethod
    def upload_status(self, task_id: str) -> Document | None:
        """The state of an upload task.

        Args:
            task_id: What ``start_upload`` returned.

        Returns:
            ``status`` (``running``, ``done`` or ``error``), ``stage``, ``error``, ``downloaded_images``, ``uploaded``, ``total``,
            ``rewritten``, ``log`` and ``dry_run``; None for an unknown task.

        Example::

            s3.upload_status(task_id)["status"]
        """


class S3Config(ABC):
    """What the module takes from the settings and the environment."""
    @abstractmethod
    def remotes(self) -> list[Remote]:
        """The saved remotes.

        Returns:
            The remotes, with their keys.

        Example::

            config.remotes()
        """

    @abstractmethod
    def retries(self) -> Retries:
        """How an upload retries.

        Returns:
            The retries.

        Example::

            config.retries().attempts
        """

    @abstractmethod
    def environment_credentials(self) -> tuple[str | None, str | None]:
        """The keys of the environment variables.

        Returns:
            The access key and the secret key, each None if not set.

        Example::

            access, secret = config.environment_credentials()
        """


class ObjectStore(ABC):
    """The storage the objects go to."""
    @abstractmethod
    def check_bucket(self, connection: Connection) -> None:
        """Checks that a bucket can be reached with these keys.

        Args:
            connection: The bucket and its keys.

        Raises:
            BadCredentials: Access is denied.
            InvalidValue: There is no such bucket.
            RepositoryError: Anything else.

        Example::

            store.check_bucket(Connection(bucket="public", access_key=key, secret_key=secret))
        """

    @abstractmethod
    def exists(self, connection: Connection, key: str) -> bool:
        """Whether an object is in a bucket already.

        Args:
            connection: The bucket and its keys.
            key: The key of the object.

        Returns:
            True when it is.

        Raises:
            BadCredentials: Access is denied.
            RepositoryError: The endpoint cannot be reached or answers something unexpected.

        Example::

            store.exists(connection, "dona-24/1.0.0/camtrapdp-remote.zip")
        """

    @abstractmethod
    def uploader(self, connection: Connection, retries: Retries) -> Callable[[Path, str], None]:
        """What uploads files to a bucket, with one client for all of them.

        Args:
            connection: The bucket and its keys.
            retries: How what is transient is retried.

        Returns:
            ``upload(path, key)``.

        Example::

            upload = store.uploader(connection, Retries(3, 2.0, 8))
            upload(Path("IMG_0001.JPG"), "a1/b2/a1b2c3")
        """
