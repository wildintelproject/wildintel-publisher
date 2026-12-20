"""Gates, credentials and the way a publication is run: through the web API, as the wizard does."""
from __future__ import annotations

import os
import time
import uuid
from itertools import combinations, permutations
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from . import remote

REPOS = ("zenodo", "b2share", "hfh")  # the Hub last, so it can cite the others
NEEDED = {
    "hfh": ("WILDINTEL_E2E_HF_TOKEN", "WILDINTEL_E2E_HF_NAMESPACE"),
    "zenodo": ("WILDINTEL_E2E_ZENODO_TOKEN",),
    "b2share": ("WILDINTEL_E2E_B2SHARE_TOKEN", "WILDINTEL_E2E_B2SHARE_COMMUNITY"),
}
MINUTES = 15


def orders() -> list[tuple[str, ...]]:
    pick = permutations if os.environ.get("WILDINTEL_E2E_ALL_ORDERS") else combinations
    return [chosen for size in (1, 2, 3) for chosen in pick(REPOS, size)]


def pytest_collection_modifyitems(items):
    if not os.environ.get("WILDINTEL_E2E"):
        for item in items:
            if Path(__file__).parent in item.path.parents:
                item.add_marker(pytest.mark.skip(reason="set WILDINTEL_E2E=1 to run the end-to-end tests"))


def credentials(*repos: str) -> dict[str, str]:
    """The variables these repositories need; the test is skipped without them."""
    missing = [name for repo in repos for name in NEEDED[repo] if not os.environ.get(name)]
    if missing:
        pytest.skip(f"missing {', '.join(missing)}")
    return {name: os.environ[name] for repo in repos for name in NEEDED[repo]}


@pytest.fixture
def publishing_allowed():
    if not os.environ.get("WILDINTEL_E2E_PUBLISH"):
        pytest.skip("set WILDINTEL_E2E_PUBLISH=1: it publishes records that cannot be deleted")


@pytest.fixture
def client():
    from wildintel_publisher.web.main import app

    with TestClient(app) as opened:
        yield opened


@pytest.fixture
def hub_repo(request):
    """A name for a dataset of the Hub, which is deleted afterwards."""
    name = f"wip-e2e-yolo-{uuid.uuid4().hex[:8]}"
    namespace, token = os.environ.get("WILDINTEL_E2E_HF_NAMESPACE"), os.environ.get("WILDINTEL_E2E_HF_TOKEN")
    repo_id = f"{namespace or 'nobody'}/{name}"
    yield repo_id
    if namespace and token and os.environ.get("WILDINTEL_E2E_PUBLISH"):
        remote.delete_hub_dataset(token, repo_id)


def answer(response) -> dict:
    assert response.status_code == 200, response.text
    return response.json()


def take_source(client: TestClient, source: Path, version: str) -> tuple[str, str]:
    """The first steps of the wizard: the source, its working copy and the metadata."""
    taken = answer(client.post("/api/yolo/resolve-local-source", json={"path": str(source)}))
    assert taken.get("workingDir"), taken
    working, task_id = taken["workingDir"], taken["taskId"]
    answer(client.post("/api/camtrapdp/generate-metadata", json={
        "input_dir": working, "product_type": "yolo", "session_task_id": task_id,
    }))
    return working, task_id


def repo_config(repo: str, output_dir: Path, *, repo_id: str, previous: dict, dry_run: bool) -> dict:
    config: dict = {"repo": repo, "output_dir": str(output_dir / repo)}
    if repo == "hfh":
        config.update(repo_id=repo_id, private=True)
        if not dry_run:
            config["token"] = os.environ["WILDINTEL_E2E_HF_TOKEN"]
        return config
    config["environment"] = "sandbox"
    if repo == "zenodo":
        if not dry_run:
            config["token"] = os.environ["WILDINTEL_E2E_ZENODO_TOKEN"]
        if "zenodo" in previous:
            config["existing_deposition_id"] = previous["zenodo"]
    else:
        if not dry_run:
            config["token"] = os.environ["WILDINTEL_E2E_B2SHARE_TOKEN"]
            config["community_id"] = os.environ["WILDINTEL_E2E_B2SHARE_COMMUNITY"]
        if "b2share" in previous:
            config["existing_record_id"] = previous["b2share"]
    return config


def finished(client: TestClient, task_id: str) -> dict:
    """Waits for a publication to stop."""
    end = time.monotonic() + MINUTES * 60
    while time.monotonic() < end:
        state = answer(client.get(f"/api/publish/{task_id}"))
        if state["status"] != "running":
            return state
        time.sleep(1)
    raise AssertionError(f"still running after {MINUTES} minutes")


def publish(client, source: Path, version: str, configs: list[dict], *, dry_run: bool = False) -> dict:
    working, task_id = take_source(client, source, version)
    started = answer(client.post("/api/publish/start", json={
        "input_dir": working, "repos": configs, "version": version, "dry_run": dry_run, "session_task_id": task_id,
    }))
    return finished(client, started["task_id"])


def record_id(state: dict, repo: str) -> str:
    """The id of the record, from its address."""
    return state["repos"][repo]["repo_url"].rstrip("/").split("/")[-1]
