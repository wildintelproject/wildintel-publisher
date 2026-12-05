"""What an upload to S3 tries again: boto3's `upload_file` wraps what the service answered in an error of its own."""
import pytest
from boto3.exceptions import S3UploadFailedError
from botocore.exceptions import ClientError, ConnectionClosedError, EndpointConnectionError

from wildintel_publisher.modules.s3.domain.objects import Connection
from wildintel_publisher.modules.s3.domain.ports import Retries
from wildintel_publisher.modules.s3.infrastructure import boto_store


def refusal(status: int, code: str) -> ClientError:
    return ClientError({"Error": {"Code": code}, "ResponseMetadata": {"HTTPStatusCode": status}}, "PutObject")


class FailingClient:
    """Fails every upload as boto3 does."""

    def __init__(self, failure: Exception) -> None:
        self.failure, self.calls = failure, 0

    def upload_file(self, *args, **kwargs):
        self.calls += 1
        if not isinstance(self.failure, ClientError):
            raise self.failure
        try:
            raise self.failure
        except ClientError as exc:
            raise S3UploadFailedError(f"Failed to upload: {exc}")


@pytest.mark.parametrize("failure, tries", [
    (refusal(500, "InternalError"), 3),
    (refusal(503, "SlowDown"), 3),
    (refusal(400, "RequestTimeout"), 3),
    (EndpointConnectionError(endpoint_url="https://s3.example.org"), 3),
    (ConnectionClosedError(endpoint_url="https://s3.example.org"), 3),
    (refusal(403, "AccessDenied"), 1),
    (refusal(404, "NoSuchBucket"), 1),
])
def test_only_what_is_passing_is_tried_again(tmp_path, monkeypatch, failure, tries):
    client = FailingClient(failure)
    monkeypatch.setattr(boto_store, "_client", lambda connection: client)
    upload = boto_store.BotoStore().uploader(
        Connection(bucket="public", access_key="a", secret_key="s"), Retries(attempts=3, wait_seconds=0, download_workers=1),
    )

    with pytest.raises((S3UploadFailedError, EndpointConnectionError, ConnectionClosedError)):
        upload(tmp_path / "IMG.jpg", "a1/b2/a1b2")

    assert client.calls == tries
