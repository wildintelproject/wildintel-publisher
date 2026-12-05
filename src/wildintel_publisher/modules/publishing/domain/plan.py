"""The rules of a publication to several repositories in one run: what each one accepts, its states and what a dry run
makes up. How the run goes is told in application/publish.py."""
from __future__ import annotations

import random
import re
import uuid

from wildintel_publisher.modules.repositories.b2share.domain import record as b2share
from wildintel_publisher.modules.repositories.hfh.domain import repository as hfh
from wildintel_publisher.modules.products.domain.envelope import CAMTRAPDP, SOFTWARE
from wildintel_publisher.modules.repositories.zenodo.domain import deposit as zenodo
from wildintel_publisher.shared.errors import InvalidRequest, NotAccepted

DEFAULT_TIMEOUT = 60

# Whoever calls, these hold; a type not named here goes anywhere. A software has no biodiversity or media content.
ALLOWED_REPOS_BY_PRODUCT_TYPE: dict[str, set[str]] = {SOFTWARE: {"zenodo", "b2share"}}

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
SECRET_CFG_KEYS = {"token", "password"}


def require_order(repos: list[str]) -> None:
    """GBIF reads what Hugging Face writes in the product on its turn, so Hugging Face goes first.

    Raises:
        InvalidRequest: GBIF is listed before Hugging Face.
    """
    if "hfh" in repos and "gbif" in repos and repos.index("hfh") > repos.index("gbif"):
        raise InvalidRequest("Hugging Face Hub must be listed before GBIF when both are selected.")


def require_repo_allowed(product_type: str, repo: str) -> None:
    allowed = ALLOWED_REPOS_BY_PRODUCT_TYPE.get(product_type)
    if allowed is not None and repo not in allowed:
        raise NotAccepted(
            f"{repo!r} does not accept {product_type!r} products — allowed repositories for "
            f"{product_type!r} are: {', '.join(sorted(allowed))}."
        )


def default_primary_doi_source(product_type: str, repos: list[dict]) -> str | None:
    """HFH's primary DOI when none was chosen: for every type but Camtrap DP (whose wizard asks), Zenodo's, else B2SHARE's."""
    if product_type == CAMTRAPDP:
        return None
    selected = {cfg["repo"] for cfg in repos}
    return next((repo for repo in ("zenodo", "b2share") if repo in selected), None)


def initial_repo_status() -> dict:
    return {
        "status": "pending", "stage": "", "error": None, "repo_url": None, "doi": None, "pid": None, "output_dir": None,
        # gbif only: None until tried, then whether its DOI reached HFH's citation, and whether its endpoint was moved
        # from HFH's "main" to the tag.
        "doi_synced_to_hfh": None, "archive_repointed_to_tag": None,
    }


def archive_url_for_tag(archive_url: str, version: str) -> str | None:
    """A Hugging Face "resolve/<branch>/<file>" address with `version` as the branch; None if it is not one."""
    match = re.match(r"^(https://huggingface\.co/datasets/[^/]+/[^/]+/resolve/)[^/]+(/.+)$", archive_url)
    return f"{match.group(1)}{version}{match.group(2)}" if match else None


def dry_run_id() -> str:
    return uuid.uuid4().hex[:8]


def dry_run_hfh_url(cfg: dict) -> str:
    return f"https://huggingface.co/datasets/{cfg.get('repo_id') or f'dry-run/{dry_run_id()}'}"


def dry_run_zenodo_record(cfg: dict) -> dict:
    """A made-up zenodo_record.json, good enough for the DOIs to be crossed."""
    deposition_id = random.randint(1_000_000, 9_999_999)
    environment = cfg.get("environment") or "sandbox"
    return {
        "deposition_id": deposition_id, "environment": environment, "doi": f"{DRY_RUN_DOI_PREFIX}/zenodo.{deposition_id}",
        "record_url": f"{zenodo.base_url(environment)}/records/{deposition_id}", "published": False,
    }


def dry_run_b2share_record(cfg: dict) -> dict:
    record_id = dry_run_id()
    environment = cfg.get("environment") or "sandbox"
    return {
        "record_id": record_id, "environment": environment, "pid": f"{DRY_RUN_DOI_PREFIX}/b2share.{record_id}",
        "pid_kind": "doi", "record_url": f"{b2share.base_url(environment)}/records/{record_id}", "published": False,
    }
