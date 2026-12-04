"""What a Zenodo deposition is told and what it answers. sandbox.zenodo.org for tests (no real DOI), zenodo.org for real."""
from __future__ import annotations

from typing import Optional

DEFAULT_VERSION = "1.0"
# A DOI source, unlike HFH: see modules.publishing.
PROVIDES_DOI = True
ENVIRONMENTS = ("sandbox", "production")

README_FILENAME = "README.md"
CITATION_FILENAME = "CITATION.cff"
RECORD_FILENAME = "zenodo_record.json"
SANDBOX_DOI_DESCRIPTION = "Zenodo Sandbox DOI for workflow testing only"
SANDBOX_NOTES = (
    "This CITATION.cff contains a Zenodo Sandbox DOI for workflow testing only. "
    "Do not use the Sandbox DOI for formal citation."
)
CITATION_MESSAGE = "If you use this dataset, please cite it as below."
REPOSITORY_CODE = "https://github.com/wildintelproject/wildintel-publisher"

# The zip of a self-contained record holds the images too: Zenodo keeps loose files, no folders.
SELF_CONTAINED_ZIP_FILENAME = "camtrapdp.zip"
# Zenodo's cap per file; images are shrunk to try to stay under it, and the zip is checked anyway.
DEFAULT_MAX_ZIP_BYTES = 50 * 1024 ** 3
DEFAULT_MIN_IMAGE_EDGE = 640
# What the README cites in self-contained mode until the DOI is reserved. Never replaced in the sandbox.
PLACEHOLDER_CITATION_URL = "(DOI assigned by Zenodo upon publication)"
PLACEHOLDER_REPO_ID = "REPLACE_WITH_HF_USER/dataset"
# Which file the record's page previews first; unset, Zenodo takes the checksums, first in alphabetical order.
DEFAULT_PREVIEW_FILENAME = README_FILENAME

SEARCH_PAGE_SIZE = 100
SEARCH_MAX_PAGES = 50


def base_url(environment: str) -> str:
    return "https://sandbox.zenodo.org" if environment == "sandbox" else "https://zenodo.org"


def api_base_url(environment: str) -> str:
    return f"{base_url(environment)}/api"


def zip_filename(product_type: str) -> str:
    return SELF_CONTAINED_ZIP_FILENAME if product_type == "camtrapdp" else f"{product_type}.zip"


def citation_url(*, self_contained: bool, hfh_repo_id: Optional[str], homepage: Optional[str]) -> str:
    """What the README cites: the DOI to come, else the Hugging Face dataset, else the product's homepage."""
    if self_contained:
        return PLACEHOLDER_CITATION_URL
    if hfh_repo_id:
        return f"https://huggingface.co/datasets/{hfh_repo_id}"
    return homepage or f"https://huggingface.co/datasets/{PLACEHOLDER_REPO_ID}"


def deposition_summary(deposition: dict, versions: dict[str, str]) -> dict:
    metadata = deposition.get("metadata") or {}
    return {
        "id": str(deposition["id"]), "title": metadata.get("title") or "(untitled)",
        "version": metadata.get("version") or versions.get(str(deposition["id"])),
        "published": (metadata.get("publication_date") or deposition.get("created") or "")[:10] or None,
    }


def extract_reserved_doi(deposition: dict) -> Optional[str]:
    """Prioridad: metadata.prereserve_doi.doi (draft con prereserve_doi=True) ->
    metadata.doi (ya publicado) -> doi de nivel superior (también solo tras publicar)."""
    metadata = deposition.get("metadata", {})
    if isinstance(metadata, dict):
        prereserve = metadata.get("prereserve_doi")
        if isinstance(prereserve, dict) and prereserve.get("doi"):
            return str(prereserve["doi"])
        if metadata.get("doi"):
            return str(metadata["doi"])
    if deposition.get("doi"):
        return str(deposition["doi"])
    return None


def is_already_published(deposition: dict) -> bool:
    if deposition.get("submitted") is True:
        return True
    if str(deposition.get("state", "")).lower() in {"done", "published"}:
        return True
    links = deposition.get("links", {})
    if isinstance(links, dict) and not links.get("publish"):
        if deposition.get("record_id") or deposition.get("doi"):
            return True
    return False


def build_zenodo_metadata(
    *, title: str, description: str, authors: list, license_id: str, communities: Optional[str],
    related_identifier_url: Optional[str], version: Optional[str] = None,
    collection_period: Optional[dict] = None,
) -> dict:
    """Metadata for Zenodo's (legacy) deposit API. `collection_period`
    ({"start", "end"} ISO dates, metadata.json's own) becomes a "Collected"
    entry under "Dates". The record's "copyright" is NOT here: this API drops
    it silently — it is set through the InvenioRDM
    one (ZenodoApi.set_default_preview)."""
    creators = []
    for author in authors:
        if author.get("given_names"):
            name = f"{author.get('family_names', '')}, {author.get('given_names', '')}"
        else:
            name = author.get("name", "")
        creator = {"name": name}
        if author.get("affiliation"):
            creator["affiliation"] = author["affiliation"]
        creators.append(creator)

    metadata = {
        "title": title,
        "upload_type": "dataset",
        "description": description,
        "creators": creators,
        "access_right": "open",
        "license": license_id.lower(),
        "prereserve_doi": True,
    }
    if version:
        # The dataset's own version — shown on the record page, instead of
        # Zenodo's own "v1/v2..." numbering of its record versions.
        metadata["version"] = version
    if collection_period:
        metadata["dates"] = [{
            "type": "collected",
            "start": collection_period["start"],
            "end": collection_period["end"],
            "description": "Period during which the data was collected.",
        }]
    if related_identifier_url:
        metadata["related_identifiers"] = [
            {"identifier": related_identifier_url, "relation": "isSupplementTo", "resource_type": "dataset", "scheme": "url"}
        ]
    if communities:
        community_slugs = [c.strip() for c in communities.split(",") if c.strip()]
        if community_slugs:
            metadata["communities"] = [{"identifier": slug} for slug in community_slugs]

    return metadata
