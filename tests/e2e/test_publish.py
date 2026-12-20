"""Real publications in the test environments: a dataset, then a new version of it."""
import os
import shutil
from pathlib import Path

import pytest

from . import checks, dataset, remote
from .conftest import answer, credentials, finished, orders, publish, record_id, repo_config, take_source

BASE = {"zenodo": remote.ZENODO, "b2share": remote.B2SHARE}


def _download(repo: str, state: dict, version: str, repo_id: str, target: Path) -> Path:
    if repo == "hfh":
        token = os.environ["WILDINTEL_E2E_HF_TOKEN"]
        assert version in remote.hub_tags(token, repo_id)
        return remote.hub_files(token, repo_id, version, target)
    token = os.environ[f"WILDINTEL_E2E_{repo.upper()}_TOKEN"]
    return remote.record_files(BASE[repo], token, record_id(state, repo), target)


def _check_publication(state: dict, repos, version: str, repo_id: str, source: Path, work: Path) -> None:
    assert state["status"] == "done", state
    identifiers = {r: s.get("doi") or s.get("pid") for r, s in state["repos"].items()}
    for repo in repos:
        download = _download(repo, state, version, repo_id, work / repo / "download")
        checks.checksums_hold(download)
        checks.same_dataset(checks.unpacked(download, work / repo / "unpacked"), source)
        checks.cites(download, [i for other, i in identifiers.items() if i and other != repo])
        assert f"version: {version}" in (download / "CITATION.cff").read_text(encoding="utf-8").replace('"', "").replace("'", "")


@pytest.mark.parametrize("repos", orders(), ids="-".join)
def test_a_dataset_and_then_a_new_version_of_it(publishing_allowed, client, hub_repo, tmp_path, repos):
    credentials(*repos)
    source = dataset.create(tmp_path / "source")
    first_source = shutil.copytree(source, tmp_path / "as-first-published")

    def run(version: str, previous: dict) -> dict:
        configs = [
            repo_config(r, tmp_path / "out" / version, repo_id=hub_repo, previous=previous, dry_run=False) for r in repos
        ]
        return publish(client, source, version, configs)

    first = run("1.0", {})
    _check_publication(first, repos, "1.0", hub_repo, first_source, tmp_path / "check-1.0")

    dataset.revise(source)
    second = run("1.1", {r: record_id(first, r) for r in repos if r != "hfh"})
    _check_publication(second, repos, "1.1", hub_repo, source, tmp_path / "check-1.1")

    for repo in repos:
        if repo != "hfh":
            assert record_id(second, repo) != record_id(first, repo), "the new version is the same record"
        # The first version is still as it was published.
        again = _download(repo, first, "1.0", hub_repo, tmp_path / "again" / repo)
        checks.same_dataset(checks.unpacked(again, tmp_path / "again" / f"{repo}-unpacked"), first_source)


@pytest.mark.parametrize("repo", ["zenodo", "b2share", "hfh"])
def test_a_zip_as_source(publishing_allowed, client, hub_repo, tmp_path, repo):
    credentials(repo)
    source = dataset.create(tmp_path / "source")
    archive = dataset.zipped(source, tmp_path / "source.zip")
    config = repo_config(repo, tmp_path / "out", repo_id=hub_repo, previous={}, dry_run=False)
    state = publish(client, archive, "1.0", [config])
    _check_publication(state, [repo], "1.0", hub_repo, source, tmp_path / "check")


def test_a_publication_that_failed_halfway_is_resumed(publishing_allowed, client, hub_repo, tmp_path):
    credentials("zenodo", "hfh")
    source = dataset.create(tmp_path / "source")
    configs = [
        repo_config(r, tmp_path / "out", repo_id=hub_repo, previous={}, dry_run=False) for r in ("zenodo", "hfh")
    ]
    wrong = [configs[0], {**configs[1], "token": "hf_not_a_token"}]
    working, task_id = take_source(client, source, "1.0")
    answer(client.post("/api/publish/start", json={
        "input_dir": working, "repos": wrong, "version": "1.0", "session_task_id": task_id,
    }))
    failed = finished(client, task_id)
    assert failed["status"] == "error" and failed["repos"]["zenodo"]["status"] != "error", failed

    answer(client.post(f"/api/publish/sessions/{task_id}/resume", json={"repos": configs, "version": "1.0"}))
    state = finished(client, task_id)
    _check_publication(state, ["zenodo", "hfh"], "1.0", hub_repo, source, tmp_path / "check")
