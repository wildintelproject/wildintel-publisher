"""Which DOIs the repositories of a publication have, and which one each should cite first."""
from __future__ import annotations

from typing import NamedTuple, Optional

from wildintel_publisher.modules.repositories.b2share.domain import record as b2share
from wildintel_publisher.modules.repositories.hfh.domain import repository as hfh
from wildintel_publisher.modules.repositories.zenodo.domain import deposit as zenodo

REPO_RULES = {"hfh": hfh, "zenodo": zenodo, "b2share": b2share}
REPO_LABELS = {"hfh": "Hugging Face Hub", "zenodo": "Zenodo", "b2share": "B2SHARE (EUDAT)"}


class RepoIdentifier(NamedTuple):
    repo: str
    value: str
    url: str


def provides_doi(repo: str) -> bool:
    return REPO_RULES[repo].PROVIDES_DOI


def identifier_of(repo: str, record: dict) -> Optional[RepoIdentifier]:
    """The DOI in a repository's own record, if it has one yet. Of B2SHARE only a real DOI: its other PID only comes
    after publishing, when the crossing is over."""
    if repo == "zenodo":
        value = record.get("doi")
    elif repo == "b2share" and record.get("pid_kind") == "doi":
        value = record.get("pid")
    else:
        value = None
    return RepoIdentifier(repo=repo, value=value, url=f"https://doi.org/{value}") if value else None


def primary_source(repo: str, chosen: Optional[str], others: list[RepoIdentifier]) -> Optional[str]:
    """For a repository with no DOI of its own: the chosen one, else the only candidate."""
    if not provides_doi(repo) and chosen is None and len(others) == 1:
        return others[0].repo
    return chosen
