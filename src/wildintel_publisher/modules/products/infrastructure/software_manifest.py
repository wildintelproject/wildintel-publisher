"""What a software repository says of itself, beyond its CITATION.cff: the optional ``software.yaml``, the keywords, contact and
references of the CITATION.cff, and the technical data of a ``codemeta.json``, and the ``codemeta.json`` the record gets.

Nothing is invented. When two files say the same, ``software.yaml`` wins over CITATION.cff and this over codemeta.json.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from wildintel_publisher.modules.products.infrastructure import product
from wildintel_publisher.modules.products.infrastructure.card_yaml import load_card_yaml
from wildintel_publisher.modules.products.infrastructure.yolo_documentation import Contact, Grant, Publication, Text, TextList
from wildintel_publisher.shared.errors import InvalidProduct
from wildintel_publisher.shared.keywords import normalize_keywords
from wildintel_publisher.shared.language import normalize_language

SOFTWARE_YAML_FILENAME = "software.yaml"
CODEMETA_FILENAME = "codemeta.json"
_CODEMETA_CONTEXT = "https://w3id.org/codemeta/3.0"


class SoftwareManifest(BaseModel):
    """What ``software.yaml`` may say. All optional: it adds to CITATION.cff, which stays the required source.

    A key it does not know is refused, so that a misspelt one is not silently lost.
    """

    model_config = ConfigDict(extra="forbid", coerce_numbers_to_str=True)

    title: Text = None
    description: Text = None
    version: Text = None
    license: Text = None
    homepage: Text = None
    repository: Text = None
    documentation_url: Text = None
    issue_tracker: Text = None
    development_status: Text = None
    keywords: list[str] = Field(default_factory=list)
    authors: list[product.ProductAuthor] = Field(default_factory=list)
    contact: Contact | None = None
    contributors: list[product.ProductContributor] = Field(default_factory=list)
    # Of the documentation: three letters ISO 639-3.
    language: Text = None
    programming_languages: TextList = Field(default_factory=list)
    operating_systems: TextList = Field(default_factory=list)
    requirements: TextList = Field(default_factory=list)
    # How it is run and built (CodeMeta's runtimePlatform, applicationCategory, releaseNotes, buildInstructions, contIntegration).
    runtime_platform: TextList = Field(default_factory=list)
    application_category: Text = None
    release_notes: Text = None
    build_instructions: Text = None
    continuous_integration: Text = None
    # How to install and use it, how to contribute and what hardware it needs: they go to the README of the record.
    installation: Text = None
    usage: Text = None
    contributing: Text = None
    hardware: TextList = Field(default_factory=list)
    # Who holds the rights, for the copyright of the record (as in the other products).
    copyright_holders: TextList = Field(default_factory=list)
    grants: list[Grant] = Field(default_factory=list)
    related_publications: list[Publication] = Field(default_factory=list)
    related_works: list[product.ProductRelatedWork] = Field(default_factory=list)

    @field_validator("keywords", mode="before")
    @classmethod
    def _keywords_as_a_list(cls, value: Any) -> list[str]:
        """Takes a list, or words separated by commas."""
        return normalize_keywords(value)

    @field_validator("language")
    @classmethod
    def _a_language(cls, value: Optional[str]) -> Optional[str]:
        """The language as three letters."""
        return normalize_language(value) if value else None


def read_manifest(directory: Path) -> SoftwareManifest:
    """Reads ``software.yaml``; an empty manifest if there is none.

    Args:
        directory: The repository.

    Returns:
        What it says.

    Raises:
        InvalidProduct: it is not YAML or something in it is not valid.
    """
    path = directory / SOFTWARE_YAML_FILENAME
    if not path.is_file():
        return SoftwareManifest()
    try:
        return SoftwareManifest.model_validate(load_card_yaml(path.read_text(encoding="utf-8")) or {})
    except (OSError, UnicodeDecodeError, yaml.YAMLError, ValidationError) as exc:
        raise InvalidProduct(f"{path} is not valid: {exc}") from exc


def _names(value: Any) -> list[str]:
    """The names of a codemeta field that may be a text, a thing with a name, or a list of them.

    Args:
        value: What the JSON has.

    Returns:
        The names.

    Examples:
        >>> _names("Python"), _names({"name": "Linux"}), _names(["a", {"name": "b"}, 3]), _names(None)
        (['Python'], ['Linux'], ['a', 'b'], [])
    """
    if value is None:
        return []
    items = value if isinstance(value, list) else [value]
    found = []
    for item in items:
        if isinstance(item, str) and item.strip():
            found.append(item.strip())
        elif isinstance(item, dict) and isinstance(item.get("name"), str) and item["name"].strip():
            found.append(item["name"].strip())
    return found


# The text fields of codemeta.json that ``software.yaml`` has too, by the name here and there. CodeMeta 3.0 calls the last
# ``continuousIntegration``; ``contIntegration`` is the name of version 2, which a file the repository already has may still use.
_CODEMETA_TEXTS = {
    "application_category": "applicationCategory", "release_notes": "releaseNotes", "build_instructions": "buildInstructions",
    "continuous_integration": "continuousIntegration",
}
_CODEMETA_V2_TEXTS = {"continuous_integration": "contIntegration"}


def read_codemeta(directory: Path) -> dict:
    """The technical data of a ``codemeta.json`` the repository already has.

    Args:
        directory: The repository.

    Returns:
        ``programming_languages``, ``operating_systems``, ``requirements``, ``keywords``, ``issue_tracker`` and ``development_status``
        that it says; empty if there is none or it cannot be read.
    """
    try:
        data = json.loads((directory / CODEMETA_FILENAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    keywords = data.get("keywords")
    found = {
        "programming_languages": _names(data.get("programmingLanguage")),
        "operating_systems": _names(data.get("operatingSystem")),
        "requirements": _names(data.get("softwareRequirements")),
        "keywords": normalize_keywords(keywords) if keywords else [],
        "issue_tracker": data.get("issueTracker") if isinstance(data.get("issueTracker"), str) else None,
        "development_status": data.get("developmentStatus") if isinstance(data.get("developmentStatus"), str) else None,
        "runtime_platform": _names(data.get("runtimePlatform")),
        **{key: data.get(name) for key, name in _CODEMETA_V2_TEXTS.items() if isinstance(data.get(name), str)},
        **{key: data.get(name) for key, name in _CODEMETA_TEXTS.items() if isinstance(data.get(name), str)},
    }
    return {key: value for key, value in found.items() if value}


def citation_extras(data: dict) -> dict:
    """What a CITATION.cff says beyond what the adapter already reads: keywords, contact and references.

    Args:
        data: The parsed CITATION.cff.

    Returns:
        ``keywords``, ``contact`` (a list of names) and ``references`` (citation and DOI each) and, for a reference that is software or a dataset with a DOI,
        a ``related_works`` entry of that kind, when it has them.

    Examples:
        >>> citation_extras({"keywords": ["a", "b"], "contact": [{"given-names": "Ana", "family-names": "Ruiz"}],
        ...                  "references": [{"title": "T", "authors": [{"family-names": "Doe"}], "year": 2020, "doi": "10.1/x"}]})
        {'keywords': ['a', 'b'], 'contact': [{'name': 'Ana Ruiz'}], 'references': [{'citation': 'Doe (2020). T', 'doi': '10.1/x'}]}
    """
    found: dict[str, Any] = {}
    if data.get("keywords"):
        found["keywords"] = normalize_keywords(data["keywords"])
    contacts = []
    for entry in data.get("contact") or []:
        if isinstance(entry, dict):
            name = " ".join(p for p in (entry.get("given-names"), entry.get("family-names")) if p) or entry.get("name")
            if name:
                contacts.append({"name": name})
    if contacts:
        found["contact"] = contacts
    references = []
    related_works: list[dict[str, str]] = []
    for entry in data.get("references") or []:
        if not isinstance(entry, dict) or not entry.get("title"):
            continue
        def initial(a: dict) -> str:
            given = str(a.get("given-names") or "").strip()
            return f", {given[0]}." if given else ""

        who = ", ".join(
            f"{a.get('family-names') or a.get('name')}{initial(a)}" for a in entry.get("authors") or []
            if isinstance(a, dict) and (a.get("family-names") or a.get("name"))
        )
        year = f" ({entry['year']})" if entry.get("year") else ""
        reference = {"citation": f"{who}{year}. {entry['title']}".strip(". ").replace("  ", " ") if who else str(entry["title"])}
        if entry.get("doi"):
            reference["doi"] = str(entry["doi"])
            if entry.get("type") in ("software", "dataset"):
                # Not a publication: Zenodo shows the kind of what is cited, so it is a related work of that kind.
                related_works.append({"identifier": str(entry["doi"]), "relation": "references", "resource_type": entry["type"]})
                continue
        references.append(reference)
    if references:
        found["references"] = references
    if related_works:
        found["related_works"] = related_works
    return found


def merge(cff: dict, codemeta: dict, manifest: SoftwareManifest) -> dict:
    """The metadata of a repository from its three sources.

    Args:
        cff: What the adapter read of CITATION.cff, with what ``citation_extras`` adds.
        codemeta: What ``read_codemeta`` found.
        manifest: ``software.yaml``.

    Returns:
        The metadata, for ``metadata.json``; what none of them says is not in it.
    """
    out: dict[str, Any] = {**{k: v for k, v in codemeta.items() if v}, **{k: v for k, v in cff.items() if v}}
    given = manifest.model_dump(exclude_none=True, exclude_defaults=True)
    for key in (
        "title", "description", "version", "homepage", "documentation_url", "issue_tracker", "development_status", "language",
        *_CODEMETA_TEXTS, "installation", "usage", "contributing",
    ):
        if given.get(key):
            out[key] = given[key]
    if given.get("repository"):
        out["repository_code"] = given["repository"]
    if given.get("license"):
        out["license"] = {"id": given["license"], "name": given["license"], "url": ""}
    for key in ("keywords", "programming_languages", "operating_systems", "requirements", "runtime_platform", "hardware", "copyright_holders", "authors", "contributors", "grants", "related_works"):
        if given.get(key):
            out[key] = given[key]
    if given.get("related_publications"):
        out["references"] = given["related_publications"]
    if given.get("contact") and given["contact"].get("name"):
        out["contact"] = [{"name": given["contact"]["name"]}]
    return out


def _spdx_url(license_id: str) -> str:
    """The address of an SPDX license, which is how codemeta names it.

    Args:
        license_id: Its identifier.

    Returns:
        The address.

    Examples:
        >>> _spdx_url("MIT")
        'https://spdx.org/licenses/MIT'
    """
    return f"https://spdx.org/licenses/{license_id}"


def readme_url(repository: Optional[str], tag: Optional[str]) -> Optional[str]:
    """Where the README of the version is: in the repository, at its tag.

    Args:
        repository: The address of the repository.
        tag: The git tag of the version.

    Returns:
        The address on GitHub or GitLab; None for another host or without a tag, where it would be a guess.

    Examples:
        >>> readme_url("https://github.com/o/r.git", "v1.0.0")
        'https://github.com/o/r/blob/v1.0.0/README.md'
        >>> readme_url("https://gitlab.com/o/r", "1.0")
        'https://gitlab.com/o/r/-/blob/1.0/README.md'
        >>> readme_url("https://example.org/r", "1.0"), readme_url("https://github.com/o/r", None)
        (None, None)
    """
    if not (repository and tag):
        return None
    base = repository.removesuffix(".git").rstrip("/")
    if "github.com/" in base:
        return f"{base}/blob/{tag}/README.md"
    if "gitlab." in base:
        return f"{base}/-/blob/{tag}/README.md"
    return None


def build_codemeta(metadata: dict) -> str:
    """The ``codemeta.json`` of a record: the technical data of the software that Zenodo has no field for.

    Args:
        metadata: The ``metadata.json`` of the product.

    Returns:
        The JSON, CodeMeta 3.0, with only what is known.
    """
    organizations = {"RightsHolder", "HostingInstitution", "Sponsor", "ResearchGroup", "Distributor", "RegistrationAgency"}

    def person(author: dict) -> dict:
        found: dict[str, Any] = {"@type": "Organization" if author.get("type") in organizations else "Person", "name": author.get("name")}
        if author.get("orcid"):
            found["@id"] = f"https://orcid.org/{author['orcid']}"
        if author.get("affiliation"):
            org: dict[str, Any] = {"@type": "Organization", "name": author["affiliation"]}
            if author.get("ror"):
                org["@id"] = author["ror"] if str(author["ror"]).startswith("http") else f"https://ror.org/{author['ror']}"
            found["affiliation"] = org
        return found

    data: dict[str, Any] = {"@context": _CODEMETA_CONTEXT, "@type": "SoftwareSourceCode", "name": metadata.get("title")}
    for key, value in (
        ("description", metadata.get("description")), ("version", metadata.get("version")),
        ("license", _spdx_url(metadata["license"]["id"]) if metadata.get("license") else None),
        ("codeRepository", metadata.get("repository_code") or metadata.get("homepage")),
        ("issueTracker", metadata.get("issue_tracker")), ("developmentStatus", metadata.get("development_status")),
        ("url", metadata.get("homepage")), ("keywords", metadata.get("keywords")),
        ("programmingLanguage", metadata.get("programming_languages")), ("operatingSystem", metadata.get("operating_systems")),
        ("softwareRequirements", metadata.get("requirements")), ("inLanguage", metadata.get("language")),
        ("runtimePlatform", metadata.get("runtime_platform")),
        ("readme", readme_url(metadata.get("repository_code"), metadata.get("release_tag"))),
        *[(name, metadata.get(key)) for key, name in _CODEMETA_TEXTS.items()],
    ):
        if value:
            data[key] = value
    if metadata.get("authors"):
        data["author"] = [person(a) for a in metadata["authors"]]
    contributors = [{**person(c), "roleName": c.get("type")} for c in metadata.get("contributors") or []]
    if contributors:
        data["contributor"] = contributors
    if metadata.get("grants"):
        data["funding"] = [f"{g.get('funder') or g['funder_doi']} {g['code']}".strip() for g in metadata["grants"]]
    if metadata.get("documentation_url"):
        data["relatedLink"] = [metadata["documentation_url"]]
    if metadata.get("references"):
        data["referencePublication"] = [
            {"@type": "ScholarlyArticle", "name": r["citation"], **({"@id": f"https://doi.org/{r['doi']}"} if r.get("doi") else {})}
            for r in metadata["references"]
        ]
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
