"""What GBIF's Registry is told about a dataset.

GBIF hosts nothing: a dataset of type OCCURRENCE gets an endpoint of type CAMTRAP_DP, the address its crawler fetches the
package from. It takes an organization and an installation registered and endorsed by hand on gbif.org (or its sandbox,
gbif-test.org). https://www.gbif.org/developer/registry"""
from __future__ import annotations

from typing import Optional
from urllib.parse import urlparse

from wildintel_publisher.shared.errors import InvalidProduct, InvalidRequest

ENDPOINT_TYPE = "CAMTRAP_DP"
ENVIRONMENTS = ("sandbox", "production")
REGISTRY_BASE_URLS = {"sandbox": "https://api.gbif-test.org", "production": "https://api.gbif.org"}
DATASET_PAGE_URL_TEMPLATES = {
    "sandbox": "https://registry.gbif-test.org/dataset/{key}",
    "production": "https://www.gbif.org/dataset/{key}",
}
RECORD_FILENAME = "gbif_linked_dataset_record.json"


def check_environment(environment: str) -> None:
    if environment not in REGISTRY_BASE_URLS:
        raise InvalidRequest(f"GBIF.environment must be 'sandbox' or 'production', got: {environment!r}")


def is_url(value: str) -> bool:
    return value.startswith("http://") or value.startswith("https://")


def build_dataset_payload(
    *, publishing_organization_key: str, installation_key: str, title: str, description: str,
    license_url: str, registry_language: str, homepage: Optional[str] = None,
) -> dict:
    payload = {
        "publishingOrganizationKey": publishing_organization_key,
        "installationKey": installation_key,
        "type": "OCCURRENCE",
        "title": title,
        "description": description,
        "language": registry_language,
        "license": license_url,
    }
    # Left out rather than sent as "": homepage is a URI on GBIF's side.
    if homepage:
        payload["homepage"] = homepage
    return payload


def dataset_summary(dataset: dict) -> dict:
    """What the dataset search shows of GBIF's Dataset object."""
    return {
        "key": dataset["key"], "title": dataset.get("title") or "(untitled)",
        "published": (dataset.get("pubDate") or dataset.get("modified") or dataset.get("created") or "")[:10] or None,
    }


def check_media_paths_are_urls(file_paths: list[str]) -> None:
    """GBIF crawls the archive once and from then on takes media.csv's filePath as where each file lives. A relative or
    local path never resolves afterwards, even if the file is in the archive, and nothing says so anywhere.

    Raises:
        RuntimeError: if a filePath is not an absolute http(s) URL.
    """
    invalid = [p for p in file_paths if urlparse(p).scheme not in ("http", "https") or not urlparse(p).netloc]
    if invalid:
        shown = ", ".join(repr(path) for path in invalid[:5])
        remaining = f" (+{len(invalid) - 5} more)" if len(invalid) > 5 else ""
        raise InvalidProduct(
            f"media.csv has {len(invalid)} filePath value(s) that aren't a public http(s) URL: "
            f"{shown}{remaining}. GBIF never hosts the media itself, so every filePath must "
            "already be an absolute URL that resolves on its own — a relative path (e.g. "
            "'images/m1.jpg') or a local filesystem path never does, once GBIF's crawler has "
            "decompressed and discarded the archive, even if the file is right there inside it."
        )
