"""The remotes, and where an image goes in one."""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Optional
from urllib.parse import urlsplit

from wildintel_publisher.shared.errors import InvalidValue, MissingCredentials


@dataclass(frozen=True)
class Remote:
    """A saved S3-compatible bucket.

    Attributes:
        id: What the remote is asked for by.
        name: What the person calls it.
        kind: ``images`` for the public images of a package, ``archives`` for the zip that GBIF reads.
        endpoint_url: The address of the service; None for AWS S3.
        region: The region of the bucket.
        bucket: The name of the bucket.
        prefix: The folder of the bucket the images go under.
        public_base_url: Where the objects are read from, when that is a CDN or a domain of its own.
        verify_ssl: False only for a trusted endpoint with a self-signed certificate.
        access_key: The saved access key, if any.
        secret_key: The saved secret key, if any.

    Examples:
        >>> Remote(id="r1", name="My bucket").verify_ssl
        True
    """
    id: str
    name: str
    kind: str = "images"
    endpoint_url: Optional[str] = None
    region: Optional[str] = None
    bucket: Optional[str] = None
    prefix: Optional[str] = None
    public_base_url: Optional[str] = None
    verify_ssl: bool = True
    access_key: Optional[str] = None
    secret_key: Optional[str] = None


@dataclass(frozen=True)
class Connection:
    """What it takes to reach a bucket.

    Attributes:
        bucket: The name of the bucket.
        access_key: The access key.
        secret_key: The secret key.
        endpoint_url: The address of the service; None for AWS S3.
        region: The region of the bucket.
        verify_ssl: Whether the certificate of the endpoint is checked.

    Examples:
        >>> Connection(bucket="public", access_key="a", secret_key="s").endpoint_url is None
        True
    """
    bucket: Optional[str]
    access_key: str
    secret_key: str
    endpoint_url: Optional[str] = None
    region: Optional[str] = None
    verify_ssl: bool = True


def resolve_credentials(
    access_key: str | None, secret_key: str | None, remote: Remote | None, environment: tuple[str | None, str | None],
) -> tuple[str, str]:
    """The keys to use: the ones given first, then the remote's saved ones, then the environment's.

    Each key is looked for on its own, so one may come from the request and the other from the settings.

    Args:
        access_key: The access key given, if any.
        secret_key: The secret key given, if any.
        remote: The saved remote, if there is one.
        environment: The access and secret keys of the environment variables.

    Returns:
        The access key and the secret key.

    Raises:
        MissingCredentials: Either of them is nowhere to be found.

    Examples:
        >>> remote = Remote(id="r1", name="r", access_key="saved", secret_key="saved-secret")
        >>> resolve_credentials("typed", None, remote, (None, None))
        ('typed', 'saved-secret')
        >>> resolve_credentials(None, None, None, ("env", "env-secret"))
        ('env', 'env-secret')
    """
    access = access_key or (remote.access_key if remote else None) or environment[0]
    secret = secret_key or (remote.secret_key if remote else None) or environment[1]
    if not access or not secret:
        raise MissingCredentials("Missing S3 access key/secret key — provide them, or save them in the remote's settings first.")
    return access, secret


def content_key(content_hash: str, prefix: str) -> str:
    """The key of a file by the SHA-1 of its content, as git keeps its objects.

    Two folders of two characters and the whole digest as name. Files with the same bytes share one object.

    Args:
        content_hash: The SHA-1 of the content, in hexadecimal.
        prefix: The folder of the bucket to put it under; empty for none.

    Returns:
        The key of the object.

    Examples:
        >>> content_key("a1b2c3d4", "")
        'a1/b2/a1b2c3d4'
        >>> content_key("a1b2c3d4", "/images/")
        'images/a1/b2/a1b2c3d4'
    """
    return "/".join(part for part in (prefix.strip("/"), content_hash[:2], content_hash[2:4], content_hash) if part)


def public_url(
    content_hash: str, *, bucket: str, prefix: str, endpoint_url: str | None, region: str | None,
    public_base_url: str | None,
) -> str:
    """Where an object is read from.

    ``public_base_url`` if there is one; else path-style on the endpoint, which self-hosted providers need; else the address of
    AWS S3.

    Args:
        content_hash: The SHA-1 of the content.
        bucket: The name of the bucket.
        prefix: The folder of the bucket; empty for none.
        endpoint_url: The address of the service; None for AWS S3.
        region: The region, for the address of AWS S3 (``us-east-1`` if None).
        public_base_url: A CDN or a domain of its own, which already points to the bucket.

    Returns:
        The public URL of the object.

    Examples:
        >>> public_url("a1b2c3", bucket="pub", prefix="", endpoint_url=None, region=None, public_base_url=None)
        'https://pub.s3.us-east-1.amazonaws.com/a1/b2/a1b2c3'
        >>> public_url("a1b2c3", bucket="pub", prefix="", endpoint_url="https://minio.test/", region=None, public_base_url=None)
        'https://minio.test/pub/a1/b2/a1b2c3'
        >>> public_url("a1b2c3", bucket="pub", prefix="x", endpoint_url=None, region=None, public_base_url="https://cdn.test")
        'https://cdn.test/x/a1/b2/a1b2c3'
    """
    return object_url(
        content_key(content_hash, prefix), bucket=bucket, endpoint_url=endpoint_url, region=region, public_base_url=public_base_url,
    )


def object_url(key: str, *, bucket: str, endpoint_url: str | None, region: str | None, public_base_url: str | None) -> str:
    """Where an object is read from, by its key.

    Args:
        key: The key of the object.
        bucket: The name of the bucket.
        endpoint_url: The address of the service; None for AWS S3.
        region: The region, for the address of AWS S3 (``us-east-1`` if None).
        public_base_url: A CDN or a domain of its own, which already points to the bucket.

    Returns:
        The public URL of the object.

    Examples:
        >>> object_url("a/b.zip", bucket="data", endpoint_url=None, region=None, public_base_url="https://data.test/")
        'https://data.test/a/b.zip'
        >>> object_url("a/b.zip", bucket="data", endpoint_url="https://minio.test", region=None, public_base_url=None)
        'https://minio.test/data/a/b.zip'
    """
    if public_base_url:
        return f"{public_base_url.rstrip('/')}/{key}"
    if endpoint_url:
        return f"{endpoint_url.rstrip('/')}/{bucket}/{key}"
    return f"https://{bucket}.s3.{region or 'us-east-1'}.amazonaws.com/{key}"


def source_without_token(address: str) -> str:
    """Where an image came from, without what made the address work once.

    Trapper gives each image an address with a token in its query that expires, and that is not to be kept in a record that is
    public. A path within the package has nothing to remove.

    Args:
        address: The ``filePath`` it had.

    Returns:
        The address without its query and fragment; a path is returned as it is.

    Examples:
        >>> source_without_token("https://trapper.example/media/a.jpg?rt=secret#x")
        'https://trapper.example/media/a.jpg'
        >>> source_without_token("images/a.jpg")
        'images/a.jpg'
    """
    parts = urlsplit(address.strip())
    if parts.scheme not in ("http", "https"):
        return address.strip()
    return f"{parts.scheme}://{parts.netloc}{parts.path}"


def media_manifest(
    rows: list[dict[str, str]], *, sha1: dict[str, str], sha256: dict[str, str], urls: dict[str, str], actions: dict[str, str],
    failures: dict[str, str], created: str,
) -> dict[str, Any]:
    """The record of where each public image went, to repeat a publication, tell what was already copied and check it later.

    Args:
        rows: The public rows of media.csv as they were before the addresses were changed: ``mediaID``, ``fileName`` and
            ``filePath``.
        sha1: The SHA-1 of each file, by name.
        sha256: The SHA-256 of each file, by name.
        urls: The public address of each file, by name.
        actions: What the upload did with each file, by name: ``uploaded``, ``duplicate`` or ``would-upload``.
        failures: The reason each file that could not be got was not, by name.
        created: When it is made, ISO 8601.

    Returns:
        The manifest: its ``media``, each with ``media_id``, ``file_name``, ``source`` (without token), ``public_url``, ``sha1``,
        ``sha256`` and ``status`` (``uploaded``, ``duplicate``, ``failed`` or ``missing``, with ``reason`` when it failed), and a
        ``summary`` of how many there are of each status.

    Examples:
        >>> m = media_manifest(
        ...     [{"mediaID": "m1", "fileName": "a.jpg", "filePath": "https://t.org/a.jpg?rt=x"}, {"mediaID": "m2", "fileName": "b.jpg", "filePath": "b"}],
        ...     sha1={"a.jpg": "aa"}, sha256={"a.jpg": "AA"}, urls={"a.jpg": "https://m.org/aa"}, actions={"a.jpg": "uploaded"},
        ...     failures={"b.jpg": "404"}, created="2026-12-22T10:00:00+00:00")
        >>> [(e["media_id"], e["status"], e["source"]) for e in m["media"]], m["summary"]
        ([('m1', 'uploaded', 'https://t.org/a.jpg'), ('m2', 'failed', 'b')], {'uploaded': 1, 'failed': 1})
    """
    entries: list[dict[str, Any]] = []
    for row in rows:
        name = row.get("fileName") or row.get("mediaID", "")
        entry: dict[str, Any] = {
            "media_id": row.get("mediaID", ""), "file_name": name, "source": source_without_token(row.get("filePath", "")),
        }
        if name in actions:
            entry.update(public_url=urls[name], sha1=sha1[name], sha256=sha256[name], status=actions[name])
        elif name in failures:
            entry.update(public_url=None, sha1=None, sha256=None, status="failed", reason=failures[name])
        else:
            entry.update(public_url=None, sha1=None, sha256=None, status="missing")
        entries.append(entry)
    summary: dict[str, int] = {}
    for entry in entries:
        summary[entry["status"]] = summary.get(entry["status"], 0) + 1
    return {"version": 1, "created": created, "hashes": ["sha1", "sha256"], "summary": summary, "media": entries}


# A name or a version that is one part of a key: no slash, no dots alone, nothing that leads out of its folder.
_KEY_PART = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]*")


def archive_key(prefix: str, name: str, version: str, filename: str) -> str:
    """The key of an archive: one folder for each version of each dataset, which is never written twice.

    Args:
        prefix: The folder of the bucket to put it under; empty for none.
        name: The name of the dataset (``datapackage.json``'s ``name``).
        version: Its version.
        filename: The name of the file.

    Returns:
        The key of the object.

    Raises:
        InvalidValue: The name, the version or the file is not made of letters, digits and ``._+-``, or starts with a dot: it
            would not be one part of a key.

    Examples:
        >>> archive_key("/archives/", "dona-24", "1.0.0", "camtrapdp-remote.zip")
        'archives/dona-24/1.0.0/camtrapdp-remote.zip'
        >>> archive_key("", "dona-24", "2", "camtrapdp-remote.zip")
        'dona-24/2/camtrapdp-remote.zip'
        >>> archive_key("", "../x", "1", "a.zip")
        Traceback (most recent call last):
        ...
        wildintel_publisher.shared.errors.InvalidValue: The name of the dataset '../x' cannot be a folder of a bucket: use letters, digits and ._+- only.
    """
    for what, part in (("name of the dataset", name), ("version", version), ("name of the file", filename)):
        if not _KEY_PART.fullmatch(part):
            raise InvalidValue(f"The {what} {part!r} cannot be a folder of a bucket: use letters, digits and ._+- only.")
    return "/".join(p for p in (prefix.strip("/"), name, version, filename) if p)
