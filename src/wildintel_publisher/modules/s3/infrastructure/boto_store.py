"""ObjectStore with boto3."""
from __future__ import annotations

import logging
import mimetypes
from pathlib import Path
from typing import Callable

import boto3
import tenacity
from boto3.exceptions import S3UploadFailedError
from botocore.exceptions import ClientError, ConnectionError, EndpointConnectionError, HTTPClientError, NoCredentialsError

from wildintel_publisher.modules.s3.domain.objects import Connection
from wildintel_publisher.modules.s3.domain.ports import ObjectStore, Retries
from wildintel_publisher.shared.errors import BadCredentials, InvalidValue, RepositoryError

logger = logging.getLogger(__name__)

# Refusals of S3 that pass on their own, whatever their HTTP status.
_TRANSIENT_CODES = {"OperationAborted", "RequestTimeout", "SlowDown"}


def _is_transient(exc: BaseException) -> bool:
    """Whether an upload that failed is worth another try; bad keys or a bucket policy would only fail the same way again.

    ``upload_file`` hides what the service answered inside an error of its own, so it is looked for there.

    Args:
        exc: The failure.

    Returns:
        True for a failed connection, an error of the server and a request to slow down or try later.
    """
    if isinstance(exc, S3UploadFailedError):
        # With nothing inside to tell, it is tried again.
        if exc.__context__ is None:
            return True
        exc = exc.__context__
    if isinstance(exc, ClientError):
        status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
        code = exc.response.get("Error", {}).get("Code")
        return status is None or status >= 500 or status == 429 or code in _TRANSIENT_CODES
    return isinstance(exc, (ConnectionError, HTTPClientError))


def _client(connection: Connection):
    """A boto3 client for a connection.

    Args:
        connection: The bucket and its keys.

    Returns:
        The S3 client.
    """
    return boto3.client(
        "s3",
        endpoint_url=connection.endpoint_url or None,
        # SigV4 signing needs a region even against providers that ignore it.
        region_name=connection.region or "us-east-1",
        aws_access_key_id=connection.access_key,
        aws_secret_access_key=connection.secret_key,
        # False only for a trusted endpoint with a self-signed certificate.
        verify=connection.verify_ssl,
    )


class BotoStore(ObjectStore):
    """``ObjectStore`` with boto3."""
    def check_bucket(self, connection: Connection) -> None:
        """See ``ObjectStore.check_bucket``. One HeadBucket, not retried: a connection test is to fail fast and say why."""
        bucket = connection.bucket
        try:
            _client(connection).head_bucket(Bucket=bucket)
        except ClientError as exc:
            status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if status in (401, 403):
                raise BadCredentials(f"Access denied to bucket {bucket!r} — check the access key/secret key.") from exc
            if status == 404:
                raise InvalidValue(f"Bucket {bucket!r} does not exist (or isn't reachable at this endpoint/region).") from exc
            raise RepositoryError(f"S3 returned an unexpected error: {exc}") from exc
        except (EndpointConnectionError, NoCredentialsError) as exc:
            raise RepositoryError(f"Could not reach the S3 endpoint: {exc}") from exc

    def exists(self, connection: Connection, key: str) -> bool:
        """See ``ObjectStore.exists``. One HeadObject, not retried."""
        try:
            _client(connection).head_object(Bucket=connection.bucket, Key=key)
        except ClientError as exc:
            status = exc.response.get("ResponseMetadata", {}).get("HTTPStatusCode")
            if status == 404 or exc.response.get("Error", {}).get("Code") in ("404", "NoSuchKey", "NotFound"):
                return False
            if status in (401, 403):
                raise BadCredentials(f"Access denied to bucket {connection.bucket!r} — check the access key/secret key.") from exc
            raise RepositoryError(f"Could not look for {key!r} in bucket {connection.bucket!r}: {exc}") from exc
        except (EndpointConnectionError, NoCredentialsError) as exc:
            raise RepositoryError(f"Could not reach the S3 endpoint: {exc}") from exc
        return True

    def uploader(self, connection: Connection, retries: Retries) -> Callable[[Path, str], None]:
        """See ``ObjectStore.uploader``. The type of each object comes from the name of its file, as its key has no extension."""
        client = _client(connection)

        def upload(path: Path, key: str) -> None:
            # The key has no extension, so the type comes from the file's name, or browsers would download the image.
            """Uploads one file.

            Args:
                path: The file.
                key: The key of the object.
            """
            content_type = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
            for attempt in tenacity.Retrying(
                stop=tenacity.stop_after_attempt(max(1, retries.attempts)),
                wait=tenacity.wait_exponential(multiplier=max(0.0, retries.wait_seconds), min=max(0.0, retries.wait_seconds)),
                retry=tenacity.retry_if_exception(_is_transient),
                reraise=True,
            ):
                with attempt:
                    client.upload_file(str(path), connection.bucket, key, ExtraArgs={"ContentType": content_type})
            logger.debug("Uploaded %s to s3://%s/%s (%s)", path.name, connection.bucket, key, content_type)

        return upload
