"""What a B2SHARE record (EUDAT, built on InvenioRDM) is told and what it answers. trng-b2share.eudat.eu for tests,
b2share.eudat.eu for real."""
from __future__ import annotations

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
CITATION_MESSAGE = "If you use this dataset, please cite it as below."
REPOSITORY_CODE = "https://github.com/wildintelproject/wildintel-publisher"

# The zip of a self-contained record holds the images too: a record takes at most 100 files, so they cannot go one by one.
SELF_CONTAINED_ZIP_FILENAME = "camtrapdp.zip"
# B2SHARE's cap per file; images are shrunk to try to stay under it, and the zip is checked anyway.
DEFAULT_MAX_ZIP_BYTES = 20 * 1024 ** 3
DEFAULT_MIN_IMAGE_EDGE = 640
# What the README cites in self-contained mode until the DOI is reserved.
PLACEHOLDER_CITATION_URL = "(DOI assigned by B2SHARE upon publication)"
PLACEHOLDER_REPO_ID = "REPLACE_WITH_HF_USER/dataset"

SEARCH_PAGE_SIZE = 100
SEARCH_MAX_PAGES = 50


def base_url(environment: str) -> str:
    return "https://trng-b2share.eudat.eu" if environment == "sandbox" else "https://b2share.eudat.eu"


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


def record_summary(record: dict, versions: dict[str, str]) -> dict:
    metadata = record.get("metadata") or {}
    return {
        "id": str(record["id"]), "title": metadata.get("title") or "(untitled)",
        "version": metadata.get("version") or versions.get(str(record["id"])),
        "published": (metadata.get("publication_date") or record.get("created") or "")[:10] or None,
    }


def draft_entries(record: dict) -> set[str]:
    """The files of a draft: a mapping by name under files.entries, unlike a list."""
    return set((record.get("files") or {}).get("entries") or {})


def build_b2share_metadata(
    *, title: str, description: str, authors: list, license_id: str,
    related_identifier_url: Optional[str], version: Optional[str] = None,
) -> dict:
    """Devuelve el body completo de POST /api/records (InvenioRDM) — no solo
    "metadata": B2SHARE también exige "access"/"files" a nivel superior.
    community_id ya NO va aquí (el esquema del record no tiene un campo de
    comunidad editable) — se fija aparte, vía request_community_review, una
    vez creado el draft.

    person_or_org.type importa de verdad aquí (a diferencia de Zenodo, que
    no distingue): InvenioRDM exige family_name cuando type="personal" —
    validación real de la API, no algo opcional. Los autores de este
    proyecto llegan siempre como "entity" (nombre completo sin separar en
    nombre/apellidos — ver resolve_authors en common.py/_resolve_authors en
    yolo_adapter.py), así que se marcan "organizational" (solo exige name).
    given_names/family_names (type="personal") es el único caso con ambos
    campos ya separados, si alguna vez llega así."""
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
        entry: dict = {"person_or_org": person}
        if author.get("affiliation"):
            entry["affiliations"] = [{"name": author["affiliation"]}]
        creators.append(entry)

    metadata = {
        "resource_types": [{"id": "dataset"}],
        "title": title,
        "description": description,
        "creators": creators,
        "rights": [{"id": license_id.lower()}],
        "publisher": "EUDAT B2SHARE",
        "publication_date": datetime.now().date().isoformat(),
    }
    if version:
        metadata["version"] = version
    if related_identifier_url:
        metadata["related_identifiers"] = [{
            "identifier": related_identifier_url,
            "scheme": "url",
            "relation_type": {"id": "isidenticalto"},
        }]
    return {
        "access": {"record": "public", "files": "public"},
        "files": {"enabled": True},
        "metadata": metadata,
    }


def extract_pid(record: dict) -> tuple:
    """Devuelve (pid, kind) — kind es "doi" o "epic", para poder construir el
    resolver correcto (build_pid_url). InvenioRDM expone ambos bajo
    record["pids"] ({"doi": {"identifier": ...}, "epic": {"identifier": ...}}),
    a diferencia de la API antigua (metadata.DOI/metadata.ePIC_PID) — el
    identifier de "epic" ya viene como URL completa (http://hdl.handle.net/...),
    build_pid_url ya contempla ese caso."""
    pids = record.get("pids") or {}
    doi = pids.get("doi", {}).get("identifier") if isinstance(pids.get("doi"), dict) else None
    if doi:
        return str(doi), "doi"
    epic = pids.get("epic", {}).get("identifier") if isinstance(pids.get("epic"), dict) else None
    if epic:
        return str(epic), "epic"
    return None, None


def build_pid_url(pid: Optional[str], kind: Optional[str]) -> Optional[str]:
    if not pid:
        return None
    if pid.startswith("http"):
        return pid
    return f"http://hdl.handle.net/{pid}" if kind == "epic" else f"https://doi.org/{pid}"


def build_record_url(base_url: str, record: dict) -> Optional[str]:
    links = record.get("links", {})
    if isinstance(links, dict) and links.get("self_html"):
        return str(links["self_html"])
    record_id = record.get("id")
    return f"{base_url}/records/{record_id}" if record_id else None
