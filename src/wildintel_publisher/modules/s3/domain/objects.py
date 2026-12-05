"""The remotes, and where an image goes in one."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from wildintel_publisher.shared.errors import MissingCredentials


@dataclass(frozen=True)
class Remote:
    """A saved S3-compatible bucket."""
    id: str
    name: str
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
    """What it takes to reach a bucket."""
    bucket: Optional[str]
    access_key: str
    secret_key: str
    endpoint_url: Optional[str] = None
    region: Optional[str] = None
    verify_ssl: bool = True


def resolve_credentials(
    access_key: str | None, secret_key: str | None, remote: Remote | None, environment: tuple[str | None, str | None],
) -> tuple[str, str]:
    """Explicit values first, then the remote's saved ones, then the environment's.

    Raises:
        ValueError: if either is unavailable from every source.
    """
    access = access_key or (remote.access_key if remote else None) or environment[0]
    secret = secret_key or (remote.secret_key if remote else None) or environment[1]
    if not access or not secret:
        raise MissingCredentials("Missing S3 access key/secret key — provide them, or save them in the remote's settings first.")
    return access, secret


def content_key(content_hash: str, prefix: str) -> str:
    """The key of a file by the SHA-1 of its content, git-object style: two folders of two characters and the whole
    digest as name, under `prefix` if there is one. Files with the same bytes share one object."""
    return "/".join(part for part in (prefix.strip("/"), content_hash[:2], content_hash[2:4], content_hash) if part)


def public_url(
    content_hash: str, *, bucket: str, prefix: str, endpoint_url: str | None, region: str | None,
    public_base_url: str | None,
) -> str:
    """Where the object is read from: `public_base_url` (a CDN or own domain) if given; else path-style on the endpoint
    (self-hosted providers need it); else AWS S3's own address."""
    key = content_key(content_hash, prefix)
    if public_base_url:
        return f"{public_base_url.rstrip('/')}/{key}"
    if endpoint_url:
        return f"{endpoint_url.rstrip('/')}/{bucket}/{key}"
    return f"https://{bucket}.s3.{region or 'us-east-1'}.amazonaws.com/{key}"
