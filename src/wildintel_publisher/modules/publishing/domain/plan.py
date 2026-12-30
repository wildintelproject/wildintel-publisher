"""The rules of a publication to several repositories in one run: what each one accepts, its states and what a dry run
makes up. How the run goes is told in application/publish.py."""
from __future__ import annotations

import random
import re
import uuid

from wildintel_publisher.modules.repositories.b2share.domain import record as b2share
from wildintel_publisher.modules.repositories.hfh.domain import repository as hfh
from wildintel_publisher.modules.products.domain.envelope import AI_MODEL, CAMTRAPDP, IMAGE_GALLERY, SOFTWARE
from wildintel_publisher.modules.products.domain.hub import hub_kind, hub_url
from wildintel_publisher.modules.repositories.zenodo.domain import deposit as zenodo
from wildintel_publisher.shared.errors import InvalidRequest, NotAccepted

DEFAULT_TIMEOUT = 60

# Whoever calls, these hold; a type not named here goes anywhere. A software has no biodiversity or media content.
ALLOWED_REPOS_BY_PRODUCT_TYPE: dict[str, set[str]] = {
    SOFTWARE: {"zenodo", "b2share"},
    AI_MODEL: {"hfh", "zenodo", "b2share"},
    IMAGE_GALLERY: {"hfh", "zenodo", "b2share"},
}

# Never a real DOI prefix: a dry-run record cannot be taken for a real one.
DRY_RUN_DOI_PREFIX = "10.0000/dry-run"

# The record each repository keeps of what it uploaded, needed to release it. HFH needs none: its repo id is enough.
RECORD_FILENAME_BY_REPO = {"zenodo": zenodo.RECORD_FILENAME, "b2share": b2share.RECORD_FILENAME}
# What the session keeps of each repository (of HFH's, only the version is read back).
CAPTURED_RECORD_FILENAMES = {**RECORD_FILENAME_BY_REPO, "hfh": hfh.RECORD_FILENAME}

# "uploaded": prepared and uploaded; "done": released too. A repository past "uploaded" is never uploaded again.
FINALIZED_STAGES = {"finalized", "releasing", "done"}
UPLOADED_STAGES = {"uploaded", "finalizing"} | FINALIZED_STAGES

# Never written to the session: resuming asks for them again.
SECRET_CFG_KEYS = {"token", "password", "username"}


def require_order(repos: list[str]) -> None:
    """Checks the order of the repositories: GBIF reads what Hugging Face writes on its turn, so Hugging Face goes first.

    Args:
        repos: The repositories, in order.

    Raises:
        InvalidRequest: GBIF is listed before Hugging Face.

    Examples:
        >>> require_order(["hfh", "zenodo", "gbif"])
        >>> require_order(["gbif", "hfh"])
        Traceback (most recent call last):
            ...
        wildintel_publisher.shared.errors.InvalidRequest: Hugging Face Hub must be listed before GBIF when both are selected.
    """
    if "hfh" in repos and "gbif" in repos and repos.index("hfh") > repos.index("gbif"):
        raise InvalidRequest("Hugging Face Hub must be listed before GBIF when both are selected.")


def require_repo_allowed(product_type: str, repo: str) -> None:
    """Checks that a repository takes a type of product.

    Args:
        product_type: The type.
        repo: The repository.

    Raises:
        NotAccepted: it does not.

    Examples:
        >>> require_repo_allowed("software", "zenodo")
        >>> require_repo_allowed("software", "hfh")
        Traceback (most recent call last):
            ...
        wildintel_publisher.shared.errors.NotAccepted: 'hfh' does not accept 'software' products — allowed repositories for 'software' are: b2share, zenodo.
    """
    allowed = ALLOWED_REPOS_BY_PRODUCT_TYPE.get(product_type)
    if allowed is not None and repo not in allowed:
        raise NotAccepted(
            f"{repo!r} does not accept {product_type!r} products — allowed repositories for "
            f"{product_type!r} are: {', '.join(sorted(allowed))}."
        )


def default_primary_doi_source(product_type: str, repos: list[dict]) -> str | None:
    """Hugging Face's main DOI when none was chosen.

    Args:
        product_type: The type of product.
        repos: The configurations of the run.

    Returns:
        Zenodo, else B2SHARE, if in the run; None for a Camtrap DP, whose wizard asks.

    Examples:
        >>> default_primary_doi_source("yolo", [{"repo": "hfh"}, {"repo": "zenodo"}])
        'zenodo'
        >>> default_primary_doi_source("camtrapdp", [{"repo": "zenodo"}]) is None
        True
    """
    if product_type == CAMTRAPDP:
        return None
    selected = {cfg["repo"] for cfg in repos}
    return next((repo for repo in ("zenodo", "b2share") if repo in selected), None)


def initial_repo_status() -> dict:
    """The state of a repository before its turn.

    Returns:
        A new record, ``pending``.

    Examples:
        >>> initial_repo_status()["status"]
        'pending'
    """
    return {
        "status": "pending", "stage": "", "error": None, "repo_url": None, "doi": None, "pid": None, "output_dir": None,
        # gbif only: None until tried, then whether its DOI reached HFH's citation, and whether its endpoint was moved
        # from HFH's "main" to the tag.
        "doi_synced_to_hfh": None, "archive_repointed_to_tag": None,
    }


def archive_url_for_tag(archive_url: str, version: str) -> str | None:
    """The address of an archive of Hugging Face at a tag instead of a branch.

    Args:
        archive_url: A ``resolve/<branch>/<file>`` address.
        version: The tag.

    Returns:
        The new address, or None if it is not one of those.

    Examples:
        >>> archive_url_for_tag("https://huggingface.co/datasets/me/lynx/resolve/main/data.zip", "1.2")
        'https://huggingface.co/datasets/me/lynx/resolve/1.2/data.zip'
        >>> archive_url_for_tag("https://example.org/data.zip", "1.2") is None
        True
    """
    match = re.match(r"^(https://huggingface\.co/datasets/[^/]+/[^/]+/resolve/)[^/]+(/.+)$", archive_url)
    return f"{match.group(1)}{version}{match.group(2)}" if match else None


def dry_run_id() -> str:
    """A made-up identifier for a dry run.

    Returns:
        Eight hexadecimal characters.
    """
    return uuid.uuid4().hex[:8]


def dry_run_hfh_url(cfg: dict) -> str:
    """The address a dry run says for Hugging Face.

    Args:
        cfg: The configuration of the repository.

    Returns:
        That of its repository, or of a made-up one.

    Examples:
        >>> dry_run_hfh_url({"repo_id": "me/lynx"})
        'https://huggingface.co/datasets/me/lynx'
    """
    return hub_url(cfg.get("repo_id") or f"dry-run/{dry_run_id()}", hub_kind(cfg.get("product_type")))


def dry_run_zenodo_record(cfg: dict) -> dict:
    """A made-up ``zenodo_record.json``, good enough for the DOIs to be crossed.

    Args:
        cfg: The configuration of the repository.

    Returns:
        The record, not published, with a DOI of a prefix that is never real.
    """
    deposition_id = random.randint(1_000_000, 9_999_999)
    environment = cfg.get("environment") or "sandbox"
    return {
        "deposition_id": deposition_id, "environment": environment, "doi": f"{DRY_RUN_DOI_PREFIX}/zenodo.{deposition_id}",
        "record_url": f"{zenodo.base_url(environment)}/records/{deposition_id}", "published": False, "dry_run": True,
    }


def dry_run_b2share_record(cfg: dict) -> dict:
    """A made-up record of B2SHARE.

    Args:
        cfg: The configuration of the repository.

    Returns:
        See ``dry_run_zenodo_record``.
    """
    record_id = dry_run_id()
    environment = cfg.get("environment") or "sandbox"
    return {
        "record_id": record_id, "environment": environment, "pid": f"{DRY_RUN_DOI_PREFIX}/b2share.{record_id}",
        "pid_kind": "doi", "record_url": f"{b2share.base_url(environment)}/records/{record_id}", "published": False,
        "dry_run": True,
    }
