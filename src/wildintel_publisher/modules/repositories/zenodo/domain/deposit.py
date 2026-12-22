"""What a Zenodo deposition is told and what it answers. sandbox.zenodo.org for tests (no real DOI), zenodo.org for real."""
from __future__ import annotations

import re
from typing import Any, Optional

DEFAULT_VERSION = "1.0"
# A DOI source, unlike HFH: see modules.publishing.
PROVIDES_DOI = True
ENVIRONMENTS = ("sandbox", "production")

README_FILENAME = "README.md"
CITATION_FILENAME = "CITATION.cff"
RECORD_FILENAME = "zenodo_record.json"
SANDBOX_DOI_DESCRIPTION = "Zenodo Sandbox DOI for workflow testing only"
# What a README says after the DOI of the sandbox, which is not citable.
SANDBOX_DOI_NOTE = "(Zenodo Sandbox DOI, for testing only)"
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
# What a record shows first instead of its README, when it has it: a picture of what the images are (see image_gallery_documentation).
PREVIEW_PICTURE_FILENAME = "preview_contact_sheet.jpg"

SEARCH_PAGE_SIZE = 100
SEARCH_MAX_PAGES = 50


def base_url(environment: str) -> str:
    """The address of Zenodo.

    Args:
        environment: ``sandbox`` or ``production``.

    Returns:
        The sandbox, or zenodo.org for anything else.

    Examples:
        >>> base_url("sandbox"), base_url("production")
        ('https://sandbox.zenodo.org', 'https://zenodo.org')
    """
    return "https://sandbox.zenodo.org" if environment == "sandbox" else "https://zenodo.org"


def api_base_url(environment: str) -> str:
    """The address of Zenodo's API.

    Args:
        environment: ``sandbox`` or ``production``.

    Returns:
        It.

    Examples:
        >>> api_base_url("sandbox")
        'https://sandbox.zenodo.org/api'
    """
    return f"{base_url(environment)}/api"


def zip_filename(product_type: str) -> str:
    """The name of the zip of a self-contained record.

    Args:
        product_type: The type of the product.

    Returns:
        ``camtrapdp.zip`` for a Camtrap DP, else the type's.

    Examples:
        >>> zip_filename("camtrapdp"), zip_filename("yolo")
        ('camtrapdp.zip', 'yolo.zip')
    """
    return SELF_CONTAINED_ZIP_FILENAME if product_type == "camtrapdp" else f"{product_type}.zip"


def readme_doi_text(doi: str, environment: str) -> str:
    """What a README cites for a DOI: its address, and for the sandbox a note that it is only for testing.

    Args:
        doi: The DOI.
        environment: ``sandbox`` or ``production``.

    Returns:
        The text.

    Examples:
        >>> readme_doi_text("10.5281/zenodo.1", "production")
        'https://doi.org/10.5281/zenodo.1'
        >>> readme_doi_text("10.5072/zenodo.1", "sandbox")
        'https://doi.org/10.5072/zenodo.1 (Zenodo Sandbox DOI, for testing only)'
    """
    url = f"https://doi.org/{doi}"
    return f"{url} {SANDBOX_DOI_NOTE}" if environment == "sandbox" else url


def citation_url(*, self_contained: bool, hfh_repo_id: Optional[str], homepage: Optional[str]) -> str:
    """What the README cites: the DOI to come, else the dataset on Hugging Face Hub, else the homepage.

    Args:
        self_contained: Whether the record holds the images.
        hfh_repo_id: The dataset on the Hub, if any.
        homepage: The page of the product, if any.

    Returns:
        The address, or a placeholder.

    Examples:
        >>> citation_url(self_contained=False, hfh_repo_id="org/d", homepage=None)
        'https://huggingface.co/datasets/org/d'
        >>> citation_url(self_contained=True, hfh_repo_id="org/d", homepage=None)
        '(DOI assigned by Zenodo upon publication)'
    """
    if self_contained:
        return PLACEHOLDER_CITATION_URL
    if hfh_repo_id:
        return f"https://huggingface.co/datasets/{hfh_repo_id}"
    return homepage or f"https://huggingface.co/datasets/{PLACEHOLDER_REPO_ID}"


def deposition_summary(deposition: dict, versions: dict[str, str]) -> dict:
    """What the search shows of a deposition.

    Args:
        deposition: Zenodo's deposition.
        versions: The versions read elsewhere, by id, for those whose metadata has none.

    Returns:
        ``id``, ``title``, ``version`` and ``published``.

    Examples:
        >>> deposition_summary({"id": 7, "created": "2026-12-01T09:00:00"}, {"7": "1.1"})
        {'id': '7', 'title': '(untitled)', 'version': '1.1', 'published': '2026-12-01'}
    """
    metadata = deposition.get("metadata") or {}
    return {
        "id": str(deposition["id"]), "title": metadata.get("title") or "(untitled)",
        "version": metadata.get("version") or versions.get(str(deposition["id"])),
        "published": (metadata.get("publication_date") or deposition.get("created") or "")[:10] or None,
    }


def extract_reserved_doi(deposition: dict) -> Optional[str]:
    """The DOI of a deposition: the one reserved in a draft, else the one of a published record.

    In the sandbox the reserved one has the prefix of production (``10.5281``) while the record is registered with the one of
    the sandbox (``10.5072``): see ``doi_of_environment``.

    Args:
        deposition: Zenodo's deposition.

    Returns:
        The DOI, or None.

    Examples:
        >>> extract_reserved_doi({"metadata": {"prereserve_doi": {"doi": "10.5281/zenodo.1"}}})
        '10.5281/zenodo.1'
        >>> extract_reserved_doi({}) is None
        True
    """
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


SANDBOX_DOI_PREFIX = "10.5072"
PRODUCTION_DOI_PREFIX = "10.5281"


def doi_of_environment(doi: str, environment: str) -> str:
    """The DOI with the prefix of its environment: the sandbox reserves one with the prefix of production, and registers it with its own.

    Args:
        doi: The DOI Zenodo gave.
        environment: ``sandbox`` or ``production``.

    Returns:
        The DOI.

    Examples:
        >>> doi_of_environment("10.5281/zenodo.668608", "sandbox")
        '10.5072/zenodo.668608'
        >>> doi_of_environment("10.5281/zenodo.668608", "production")
        '10.5281/zenodo.668608'
    """
    if environment == "sandbox" and doi.startswith(f"{PRODUCTION_DOI_PREFIX}/"):
        return f"{SANDBOX_DOI_PREFIX}/{doi.removeprefix(PRODUCTION_DOI_PREFIX + '/')}"
    return doi


def is_already_published(deposition: dict) -> bool:
    """Whether a deposition is published, and so cannot be changed.

    Args:
        deposition: Zenodo's deposition.

    Returns:
        True if it is.

    Examples:
        >>> is_already_published({"submitted": True}), is_already_published({"state": "unsubmitted", "links": {"publish": "u"}})
        (True, False)
    """
    if deposition.get("submitted") is True:
        return True
    if str(deposition.get("state", "")).lower() in {"done", "published"}:
        return True
    links = deposition.get("links", {})
    if isinstance(links, dict) and not links.get("publish"):
        if deposition.get("record_id") or deposition.get("doi"):
            return True
    return False


def _doi_of(value: Optional[str]) -> Optional[str]:
    """A DOI without the address of doi.org.

    Args:
        value: What was written.

    Returns:
        The DOI, or None if blank or not one.

    Examples:
        >>> _doi_of("https://doi.org/10.1000/x"), _doi_of(" 10.1000/x "), _doi_of("nope"), _doi_of(None)
        ('10.1000/x', '10.1000/x', None, None)
    """
    text = (value or "").strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "doi.org/", "doi:"):
        if text.lower().startswith(prefix):
            text = text[len(prefix):]
    return text if text.startswith("10.") and "/" in text else None


def release_url(repository: str, tag: Optional[str]) -> str:
    """The address of a release of a repository: its tag on GitHub or GitLab, else the repository itself.

    Args:
        repository: The address of the repository.
        tag: The git tag of the version, if it has one.

    Returns:
        The address.

    Examples:
        >>> release_url("https://github.com/o/r", "v1.0.0")
        'https://github.com/o/r/releases/tag/v1.0.0'
        >>> release_url("https://gitlab.com/o/r.git", "1.0")
        'https://gitlab.com/o/r/-/tags/1.0'
        >>> release_url("https://example.org/r", "1.0"), release_url("https://github.com/o/r", None)
        ('https://example.org/r', 'https://github.com/o/r')
    """
    base = repository.removesuffix(".git").rstrip("/")
    if not tag:
        return base
    if "github.com/" in base:
        return f"{base}/releases/tag/{tag}"
    if "gitlab." in base:
        return f"{base}/-/tags/{tag}"
    return base


def versioned_url(url: str, repository: Optional[str], tag: Optional[str]) -> str:
    """An address of the files of a repository, fixed to the tag of the version.

    A link to a branch (``/tree/main/docs``) shows what the branch holds when it is read, not what the version had when it was
    published. Only an address of the repository itself, on GitHub or GitLab, is changed; any other is left as it is.

    Args:
        url: The address.
        repository: The address of the repository.
        tag: The git tag of the version, if it has one.

    Returns:
        The address with the tag where the branch was.

    Examples:
        >>> versioned_url("https://github.com/o/r/tree/main/docs", "https://github.com/o/r.git", "v1.0.0")
        'https://github.com/o/r/tree/v1.0.0/docs'
        >>> versioned_url("https://gitlab.com/o/r/-/blob/dev/README.md", "https://gitlab.com/o/r", "1.0")
        'https://gitlab.com/o/r/-/blob/1.0/README.md'
        >>> versioned_url("https://docs.example.org", "https://github.com/o/r", "v1"), versioned_url("https://github.com/o/r/tree/main", None, "v1")
        ('https://docs.example.org', 'https://github.com/o/r/tree/main')
    """
    if not (repository and tag):
        return url
    base = re.escape(repository.removesuffix(".git").rstrip("/"))
    found = re.fullmatch(rf"({base}(?:/-)?/(?:tree|blob))/[^/]+((?:/.*)?)", url)
    return f"{found.group(1)}/{tag}{found.group(2)}" if found else url


def build_zenodo_metadata(
    *, title: str, description: str, authors: list, license_id: str, communities: Optional[str],
    related_identifier_url: Optional[str], version: Optional[str] = None,
    collection_period: Optional[dict] = None, product_type: Optional[str] = None,
    training_dataset: Optional[str] = None, code_url: Optional[str] = None, keywords: Optional[list] = None,
    language: Optional[str] = None, grants: Optional[list] = None, references: Optional[list] = None,
    contact: Optional[list] = None, contributors: Optional[list] = None, related_works: Optional[list] = None,
    repository_code: Optional[str] = None, release_tag: Optional[str] = None, documentation_url: Optional[str] = None,
) -> dict:
    """The metadata of a deposition, for Zenodo's legacy deposit API.

    The copyright of the record is not here: this API drops it silently; it is set through the InvenioRDM one (``ZenodoApi.set_default_preview``).

    Args:
        title: The title.
        description: The description.
        authors: ``given_names`` and ``family_names``, or ``name``, and ``affiliation`` and ``orcid``.
        license_id: The license.
        communities: Their slugs, separated by commas.
        related_identifier_url: What the record supplements.
        version: The version of the dataset, shown on the record page.
        collection_period: ``start`` and ``end``, ISO dates: a Collected date of the record.
        product_type: The type of the product; an AI model is not filed as a dataset.
        training_dataset: DOI or address of what a model was trained with.
        code_url: Address of the code of a model.
        keywords: The keywords of the record.
        language: Its language, three letters ISO 639-3.
        grants: The grants that funded it: ``funder_doi`` and ``code`` each.
        references: The publications related to it: ``citation`` and, if any, ``doi`` each. All go to ``references``; those with a DOI
            are also related identifiers ("is referenced by").
        contact: Whom to ask about it: ``name`` each, a contributor "ContactPerson". The email is not sent: the record is public.
        contributors: Others who took part, with their DataCite role: ``name``, ``type`` and, if any, ``affiliation`` and ``orcid``.
        related_works: Other works of the ecosystem: ``identifier``, ``relation`` and ``resource_type`` each.
        repository_code: Where the code of a software lives; the record is a supplement to it.
        release_tag: The git tag of the version, so that the link points at that release.
        documentation_url: Where its documentation is: the record "is documented by" it.

    Returns:
        The metadata, reserving a DOI.

    Examples:
        >>> m = build_zenodo_metadata(title="T", description="D", authors=[{"given_names": "Ana", "family_names": "Ruiz"}],
        ...                           license_id="CC-BY-4.0", communities="wildintel, ", related_identifier_url=None)
        >>> m["creators"], m["license"], m["communities"]
        ([{'name': 'Ruiz, Ana'}], 'cc-by-4.0', [{'identifier': 'wildintel'}])
    """
    creators = []
    for author in authors:
        if author.get("given_names"):
            name = f"{author.get('family_names', '')}, {author.get('given_names', '')}"
        else:
            name = author.get("name", "")
        creator = {"name": name}
        if author.get("affiliation"):
            creator["affiliation"] = author["affiliation"]
        if author.get("orcid"):
            creator["orcid"] = author["orcid"]
        creators.append(creator)

    metadata: dict[str, Any] = {
        "title": title,
        "upload_type": {"ai_model": "model", "software": "software"}.get(product_type or "", "dataset"),
        "description": description,
        "creators": creators,
        "access_right": "open",
        "license": license_id.lower(),
        "prereserve_doi": True,
    }
    if keywords:
        metadata["keywords"] = list(keywords)
    if version:
        # The dataset's own version — shown on the record page, instead of
        # Zenodo's own "v1/v2..." numbering of its record versions.
        metadata["version"] = version
    if language:
        metadata["language"] = language
    if grants:
        metadata["grants"] = [{"id": f"{g['funder_doi']}::{g['code']}"} for g in grants]
    if references:
        metadata["references"] = [
            f"{r['citation']} https://doi.org/{doi}" if (doi := _doi_of(r.get("doi"))) and doi not in r["citation"] else r["citation"]
            for r in references
        ]
    contacts = [{"name": c["name"], "type": "ContactPerson"} for c in contact or [] if c.get("name")]
    named = {c["name"] for c in contacts}
    for person in contributors or []:
        if not person.get("name") or (person.get("type") == "ContactPerson" and person["name"] in named):
            continue
        entry = {"name": person["name"], "type": person.get("type") or "Other"}
        for key in ("affiliation", "orcid"):
            if person.get(key):
                entry[key] = person[key]
        contacts.append(entry)
    if contacts:
        metadata["contributors"] = contacts
    if collection_period:
        metadata["dates"] = [{
            "type": "collected",
            "start": collection_period["start"],
            "end": collection_period["end"],
            "description": "Period during which the data was collected.",
        }]
    related = []
    if related_identifier_url:
        # What the same repository holds on Hugging Face Hub: for a model, the same artifact (the Hub keeps the files unzipped);
        # for a dataset, what its record completes.
        mirror = product_type == "ai_model"
        related.append({
            "identifier": related_identifier_url, "relation": "isIdenticalTo" if mirror else "isSupplementTo",
            "resource_type": "model" if mirror else "dataset", "scheme": "url",
        })
    if training_dataset:
        scheme = "url" if training_dataset.startswith("http") else "doi"
        related.append({"identifier": training_dataset, "relation": "isDerivedFrom", "resource_type": "dataset", "scheme": scheme})
    for reference in references or []:
        doi = _doi_of(reference.get("doi"))
        if doi:
            related.append({"identifier": doi, "relation": "references", "resource_type": "publication", "scheme": "doi"})
    if code_url:
        related.append({"identifier": code_url, "relation": "isSupplementedBy", "resource_type": "software", "scheme": "url"})
    if repository_code:
        related.append({
            "identifier": release_url(repository_code, release_tag), "relation": "isSupplementTo", "resource_type": "software",
            "scheme": "url",
        })
    if documentation_url:
        related.append({"identifier": versioned_url(documentation_url, repository_code, release_tag), "relation": "isDocumentedBy", "resource_type": "other", "scheme": "url"})
    for work in related_works or []:
        related.append({
            "identifier": work["identifier"], "relation": work["relation"], "resource_type": work.get("resource_type") or "other",
            "scheme": "doi" if _doi_of(work["identifier"]) else "url",
        })
    for entry in related:
        if entry["scheme"] == "doi" and (doi := _doi_of(entry["identifier"])):
            entry["identifier"] = doi
    if related:
        metadata["related_identifiers"] = related
    if communities:
        community_slugs = [c.strip() for c in communities.split(",") if c.strip()]
        if community_slugs:
            metadata["communities"] = [{"identifier": slug} for slug in community_slugs]

    return metadata
