"""What a B2SHARE record (EUDAT, built on InvenioRDM) is told and what it answers. trng-b2share.eudat.eu for tests,
b2share.eudat.eu for real."""
from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

DEFAULT_VERSION = "1.0"
# A DOI source, unlike HFH: see modules.publishing.
PROVIDES_DOI = True
ENVIRONMENTS = ("sandbox", "production")

README_FILENAME = "README.md"
CITATION_FILENAME = "CITATION.cff"
RECORD_FILENAME = "b2share_record.json"
PID_DESCRIPTION = "B2SHARE (EUDAT) dataset record PID/DOI"
REPOSITORY_CODE = "https://github.com/wildintelproject/wildintel-publisher"

# The zip of a self-contained record holds the images too: a record takes at most 100 files, so they cannot go one by one.
SELF_CONTAINED_ZIP_FILENAME = "camtrapdp.zip"
# B2SHARE's cap per file; images are shrunk to try to stay under it, and the zip is checked anyway.
DEFAULT_MAX_ZIP_BYTES = 20 * 1024 ** 3
DEFAULT_MIN_IMAGE_EDGE = 640
# What the README cites in self-contained mode until the DOI is reserved.
PLACEHOLDER_CITATION_URL = "(DOI assigned by B2SHARE upon publication)"
PLACEHOLDER_REPO_ID = "REPLACE_WITH_HF_USER/dataset"

# The resource type of the record, by product: the vocabulary of B2SHARE has them (checked on the sandbox and on production); the rest is a dataset.
RESOURCE_TYPES = {"ai_model": "model", "software": "software"}

SEARCH_PAGE_SIZE = 100
SEARCH_MAX_PAGES = 50


def base_url(environment: str) -> str:
    """The address of B2SHARE.

    Args:
        environment: ``sandbox`` or ``production``.

    Returns:
        The training instance for the sandbox, else the real one.

    Examples:
        >>> base_url("sandbox"), base_url("production")
        ('https://trng-b2share.eudat.eu', 'https://b2share.eudat.eu')
    """
    return "https://trng-b2share.eudat.eu" if environment == "sandbox" else "https://b2share.eudat.eu"


def api_base_url(environment: str) -> str:
    """The address of B2SHARE's API.

    Args:
        environment: ``sandbox`` or ``production``.

    Returns:
        It.

    Examples:
        >>> api_base_url("production")
        'https://b2share.eudat.eu/api'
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


def citation_url(*, self_contained: bool, hfh_repo_id: Optional[str], homepage: Optional[str]) -> str:
    """What the README cites: the DOI to come, else the dataset on Hugging Face Hub, else the homepage.

    Args:
        self_contained: Whether the record holds the images.
        hfh_repo_id: The dataset on the Hub, if any.
        homepage: The page of the product, if any.

    Returns:
        The address, or a placeholder.

    Examples:
        >>> citation_url(self_contained=False, hfh_repo_id=None, homepage="https://example.org")
        'https://example.org'
    """
    if self_contained:
        return PLACEHOLDER_CITATION_URL
    if hfh_repo_id:
        return f"https://huggingface.co/datasets/{hfh_repo_id}"
    return homepage or f"https://huggingface.co/datasets/{PLACEHOLDER_REPO_ID}"


def record_summary(record: dict, versions: dict[str, str]) -> dict:
    """What the search shows of a record.

    Args:
        record: B2SHARE's record.
        versions: The versions read elsewhere, by id, for those whose metadata has none.

    Returns:
        ``id``, ``title``, ``version`` and ``published``.

    Examples:
        >>> record_summary({"id": "ab-1", "metadata": {"title": "T", "version": "2.0"}}, {})
        {'id': 'ab-1', 'title': 'T', 'version': '2.0', 'published': None}
    """
    metadata = record.get("metadata") or {}
    return {
        "id": str(record["id"]), "title": metadata.get("title") or "(untitled)",
        "version": metadata.get("version") or versions.get(str(record["id"])),
        "published": (metadata.get("publication_date") or record.get("created") or "")[:10] or None,
    }


def draft_entries(record: dict) -> set[str]:
    """The files of a draft, which B2SHARE gives by name under ``files.entries``.

    Args:
        record: The draft.

    Returns:
        Their names.

    Examples:
        >>> sorted(draft_entries({"files": {"entries": {"a.csv": {}, "b.csv": {}}}})), draft_entries({})
        (['a.csv', 'b.csv'], set())
    """
    return set((record.get("files") or {}).get("entries") or {})


def draft_checksums(record: dict) -> dict[str, str]:
    """The files a draft holds whole, with what they hold: one whose upload did not finish has no checksum.

    Args:
        record: The draft.

    Returns:
        By name, the MD5 in hexadecimal.

    Examples:
        >>> draft_checksums({"files": {"entries": {"a.csv": {"checksum": "md5:ab12"}, "b.csv": {}}}})
        {'a.csv': 'ab12'}
    """
    entries = (record.get("files") or {}).get("entries") or {}
    return {name: entry["checksum"].removeprefix("md5:") for name, entry in entries.items() if entry.get("checksum")}


def _bare_doi(value: str) -> Optional[str]:
    """The DOI a text is, whether written bare or as an address.

    Args:
        value: The text.

    Returns:
        The bare DOI, or None if it is not one.

    Examples:
        >>> _bare_doi("https://doi.org/10.1/x"), _bare_doi("https://example.org")
        ('10.1/x', None)
    """
    bare = re.sub(r"^(https?://(dx\.)?doi\.org/|doi:)", "", value.strip(), flags=re.IGNORECASE)
    return bare if bare.startswith("10.") else None


def _related_identifier(value: str, relation: str) -> dict:
    """An entry of ``related_identifiers``.

    Args:
        value: A DOI or an address.
        relation: The DataCite relation.

    Returns:
        The entry.
    """
    doi = _bare_doi(value)
    return {"identifier": doi or value, "scheme": "doi" if doi else "url", "relation_type": {"id": relation.lower()}}


def _reference(citation: str, doi: Optional[str]) -> str:
    """A reference as text, with the address of its DOI if the text has not got it.

    Args:
        citation: The reference.
        doi: Its DOI, if any.

    Returns:
        The text.
    """
    bare = _bare_doi(doi) if doi else None
    return f"{citation} https://doi.org/{bare}" if bare and bare not in citation else citation


def build_b2share_metadata(
    *, title: str, description: str, authors: list, license_id: str,
    related_identifier_url: Optional[str], version: Optional[str] = None, keywords: Optional[list] = None,
    product_type: Optional[str] = None, training_dataset: Optional[str] = None, code_url: Optional[str] = None,
    related_works: Optional[list] = None, references: Optional[list] = None, language: Optional[str] = None,
) -> dict:
    """The whole body of a new record, not only its metadata: B2SHARE also wants ``access`` and ``files``.

    The community is not here, as a record has no field for it: it is asked for apart, once the draft is made. An author with given names is ``personal``, which B2SHARE accepts only with a family name; one with a single name is ``organizational``. The publication date is today's.

    Args:
        title: The title.
        description: The description.
        authors: ``given_names`` and ``family_names``, or ``name``, and ``affiliation`` and ``orcid``.
        license_id: The license.
        related_identifier_url: An address the record is identical to.
        version: The version of the dataset.
        keywords: The keywords of the record, which are its subjects.
        product_type: The product: a model or a software application has its own resource type, the rest are datasets.
        training_dataset: DOI or address of what a model was trained with.
        code_url: Address of the code of a model.
        related_works: Other works of the ecosystem: ``identifier`` and ``relation`` each.
        references: The publications related to it: ``citation`` and, if any, ``doi`` each.
        language: Its language, three letters ISO 639-3.

    Returns:
        The body.

    Examples:
        >>> body = build_b2share_metadata(title="T", description="D", authors=[{"name": "WildINTEL"}], license_id="CC-BY-4.0",
        ...                               related_identifier_url=None)
        >>> body["metadata"]["creators"], body["metadata"]["rights"]
        ([{'person_or_org': {'type': 'organizational', 'name': 'WildINTEL'}}], [{'id': 'cc-by-4.0'}])
        >>> body["metadata"]["resource_types"]
        [{'id': 'dataset'}]
        >>> build_b2share_metadata(title="T", description="D", authors=[{"name": "W"}], license_id="MIT", related_identifier_url=None,
        ...                        product_type="ai_model")["metadata"]["resource_types"]
        [{'id': 'model'}]
    """
    creators = []
    for author in authors:
        if author.get("given_names"):
            person: dict = {
                "type": "personal",
                "given_name": author["given_names"],
                "family_name": author.get("family_names", ""),
                "name": f"{author.get('family_names', '')}, {author['given_names']}",
            }
        else:
            person = {"type": "organizational", "name": author.get("name", "")}
        if author.get("orcid"):
            person["identifiers"] = [{"scheme": "orcid", "identifier": author["orcid"]}]
        entry: dict = {"person_or_org": person}
        if author.get("affiliation"):
            entry["affiliations"] = [{"name": author["affiliation"]}]
        creators.append(entry)

    metadata = {
        "resource_types": [{"id": RESOURCE_TYPES.get(product_type or "", "dataset")}],
        "title": title,
        "description": description,
        "creators": creators,
        "rights": [{"id": license_id.lower()}],
        "publisher": "EUDAT B2SHARE",
        "publication_date": datetime.now().date().isoformat(),
    }
    if version:
        metadata["version"] = version
    if keywords:
        metadata["subjects"] = [{"subject": keyword} for keyword in keywords]
    related = [(related_identifier_url, "isIdenticalTo"), (training_dataset, "isDerivedFrom"), (code_url, "isSupplementedBy")]
    related += [(work["identifier"], work["relation"]) for work in related_works or []]
    related += [(reference.get("doi"), "references") for reference in references or []]
    if identifiers := [_related_identifier(value, relation) for value, relation in related if value]:
        metadata["related_identifiers"] = identifiers
    if references:
        metadata["references"] = [{"reference": _reference(r["citation"], r.get("doi"))} for r in references]
    if language:
        metadata["languages"] = [{"id": language}]
    return {
        "access": {"record": "public", "files": "public"},
        "files": {"enabled": True},
        "metadata": metadata,
    }


def extract_pid(record: dict) -> tuple:
    """The PID of a record: its DOI, else its ePIC handle.

    Args:
        record: B2SHARE's record.

    Returns:
        The PID and ``doi`` or ``epic``; ``(None, None)`` if it has none yet.

    Examples:
        >>> extract_pid({"pids": {"doi": {"identifier": "10.23728/b2share.1"}}})
        ('10.23728/b2share.1', 'doi')
        >>> extract_pid({})
        (None, None)
    """
    pids = record.get("pids") or {}
    doi = pids.get("doi", {}).get("identifier") if isinstance(pids.get("doi"), dict) else None
    if doi:
        return str(doi), "doi"
    epic = pids.get("epic", {}).get("identifier") if isinstance(pids.get("epic"), dict) else None
    if epic:
        return str(epic), "epic"
    return None, None


def build_pid_url(pid: Optional[str], kind: Optional[str]) -> Optional[str]:
    """The address that resolves a PID.

    Args:
        pid: The PID; it may already be an address.
        kind: ``doi``, ``epic`` or None.

    Returns:
        The address, or None without a PID.

    Examples:
        >>> build_pid_url("10.1/x", "doi"), build_pid_url("11304/abc", "epic"), build_pid_url(None, None)
        ('https://doi.org/10.1/x', 'http://hdl.handle.net/11304/abc', None)
    """
    if not pid:
        return None
    if pid.startswith("http"):
        return pid
    return f"http://hdl.handle.net/{pid}" if kind == "epic" else f"https://doi.org/{pid}"


def build_record_url(base_url: str, record: dict) -> Optional[str]:
    """The page of a record.

    Args:
        base_url: The address of B2SHARE.
        record: The record.

    Returns:
        Its own link, else one made from its id; None without either.

    Examples:
        >>> build_record_url("https://b2share.eudat.eu", {"id": "ab-1"})
        'https://b2share.eudat.eu/records/ab-1'
    """
    links = record.get("links", {})
    if isinstance(links, dict) and links.get("self_html"):
        return str(links["self_html"])
    record_id = record.get("id")
    return f"{base_url}/records/{record_id}" if record_id else None
