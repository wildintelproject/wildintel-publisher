"""What the tests ask the repositories directly, without the app: download and delete."""
from __future__ import annotations

import shutil
from pathlib import Path

import requests

ZENODO = "https://sandbox.zenodo.org/api"
B2SHARE = "https://trng-b2share.eudat.eu/api"
TIMEOUT = 120


def record_files(base: str, token: str, record_id: str, target: Path, *, draft: bool = False) -> Path:
    """Downloads the files of a record of Zenodo or B2SHARE (both InvenioRDM)."""
    headers = {"Authorization": f"Bearer {token}"}
    address = f"{base}/records/{record_id}{'/draft' if draft else ''}/files"
    listing = requests.get(address, headers=headers, timeout=TIMEOUT)
    listing.raise_for_status()
    target.mkdir(parents=True, exist_ok=True)
    for entry in listing.json()["entries"]:
        with requests.get(entry["links"]["content"], headers=headers, stream=True, timeout=TIMEOUT) as response:
            response.raise_for_status()
            with (target / Path(entry["key"]).name).open("wb") as out:
                shutil.copyfileobj(response.raw, out)
    return target


def delete_zenodo_draft(token: str, deposition_id) -> None:
    requests.delete(
        f"{ZENODO}/deposit/depositions/{deposition_id}", headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT,
    ).raise_for_status()


def delete_b2share_draft(token: str, record_id: str) -> None:
    requests.delete(
        f"{B2SHARE}/records/{record_id}/draft", headers={"Authorization": f"Bearer {token}"}, timeout=TIMEOUT,
    ).raise_for_status()


def hub_tags(token: str, repo_id: str) -> list[str]:
    from huggingface_hub import HfApi

    return [t.name for t in HfApi(token=token).list_repo_refs(repo_id, repo_type="dataset").tags]


def hub_files(token: str, repo_id: str, revision: str, target: Path) -> Path:
    from huggingface_hub import snapshot_download

    snapshot_download(repo_id, repo_type="dataset", revision=revision, token=token, local_dir=target)
    shutil.rmtree(target / ".cache", ignore_errors=True)  # the client's own
    (target / ".gitattributes").unlink(missing_ok=True)  # the Hub's own
    return target


def delete_hub_dataset(token: str, repo_id: str) -> None:
    from huggingface_hub import HfApi

    HfApi(token=token).delete_repo(repo_id, repo_type="dataset", missing_ok=True)
