"""Unit tests for the /api/software/clone endpoints —
software_service's actual clone_repository call is mocked out (no real
network / no git needed)."""
import time
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient


def _client() -> TestClient:
    from wildintel_publisher.web.main import app
    return TestClient(app)


def _poll_clone(client: TestClient, task_id: str, *, timeout: float = 3.0) -> dict:
    """Polls GET /api/software/clone/{task_id} until it's no longer
    'running' — see test_trapper.py's own _poll_download for why `client`
    must be opened as a context manager."""
    deadline = time.monotonic() + timeout
    body: dict = {}
    while time.monotonic() < deadline:
        body = client.get(f"/api/software/clone/{task_id}").json()
        if body["status"] != "running":
            return body
        time.sleep(0.02)
    raise AssertionError(f"Clone task {task_id} did not finish within {timeout}s: {body}")


def test_clone_status_unknown_task_returns_404():
    response = _client().get("/api/software/clone/does-not-exist")
    assert response.status_code == 404


def test_clone_start_and_poll_until_done():
    from wildintel_publisher.web.main import app
    fake_path = Path("/tmp/fake-software-clone")

    # This exercises a real bug that was present until now: the /clone
    # route was a plain `def`, so software_service.start_clone_task's own
    # asyncio.create_task() had no running event loop to attach to (FastAPI
    # runs sync `def` routes in a worker thread) — the task was silently
    # dropped and this poll would hang forever. Must be `async def`, same
    # as trapper.py's own /download route.
    with patch("wildintel_publisher.modules.sources.application.software.SoftwareSourceUseCases.clone", return_value=fake_path) as mock_clone:
        with TestClient(app) as client:
            start = client.post("/api/software/clone", json={"url": "https://github.com/user/repo.git"})
            assert start.status_code == 200
            task_id = start.json()["task_id"]
            assert task_id

            body = _poll_clone(client, task_id)

    assert body == {"status": "done", "path": str(fake_path), "error": None}
    mock_clone.assert_called_once()
    assert mock_clone.call_args.args[0] == "https://github.com/user/repo.git"
    assert mock_clone.call_args.kwargs["clear_cache"] is False


def test_clone_reports_error_status_on_failure():
    from wildintel_publisher.web.main import app

    with patch("wildintel_publisher.modules.sources.application.software.SoftwareSourceUseCases.clone", side_effect=RuntimeError("git clone failed")):
        with TestClient(app) as client:
            start = client.post("/api/software/clone", json={"url": "https://github.com/user/repo.git"})
            task_id = start.json()["task_id"]

            body = _poll_clone(client, task_id)

    assert body == {"status": "error", "path": None, "error": "git clone failed"}


def test_clone_persists_a_session_that_flips_to_fetched():
    from wildintel_publisher.web.main import app
    from wildintel_publisher.entrypoints import wiring

    fake_path = Path("/tmp/fake-software-clone")
    with patch("wildintel_publisher.modules.sources.application.software.SoftwareSourceUseCases.clone", return_value=fake_path):
        with TestClient(app) as client:
            start = client.post("/api/software/clone", json={"url": "https://github.com/user/repo.git"})
            task_id = start.json()["task_id"]
            _poll_clone(client, task_id)

    manifest = wiring.build_sessions().read_manifest(task_id)
    assert manifest["phase"] == "fetched"
    assert manifest["source_type"] == "git"
    assert manifest["product_type"] == "software"
    assert manifest["fetch"]["params"] == {"url": "https://github.com/user/repo.git", "clear_cache": False}
    assert manifest["fetch"]["input_dir"] == str(fake_path)


def test_resume_clone_replays_the_original_url():
    from wildintel_publisher.web.main import app
    from wildintel_publisher.entrypoints import wiring

    with patch("wildintel_publisher.modules.sources.application.software.SoftwareSourceUseCases.clone", side_effect=RuntimeError("boom")):
        with TestClient(app) as client:
            start = client.post("/api/software/clone", json={"url": "https://github.com/user/repo.git"})
            task_id = start.json()["task_id"]
            _poll_clone(client, task_id)

    with patch("wildintel_publisher.modules.sources.application.software.SoftwareSourceUseCases.clone", return_value=Path("/tmp/out")) as mock_clone:
        with TestClient(app) as client:
            resume = client.post(f"/api/software/clone/{task_id}/resume")
            assert resume.status_code == 200, resume.text
            assert resume.json()["task_id"] == task_id
            body = _poll_clone(client, task_id)

    assert body["status"] == "done"
    assert mock_clone.call_args.args[0] == "https://github.com/user/repo.git"
    assert wiring.build_sessions().read_manifest(task_id)["phase"] == "fetched"


def test_resume_clone_rejects_an_unknown_task_id():
    response = _client().post("/api/software/clone/does-not-exist/resume")
    assert response.status_code == 400


CFF = "cff-version: 1.2.0\ntitle: Toy tool\nversion: 1.2.0\nmessage: Cite it.\nabstract: A tool.\nlicense: MIT\nauthors:\n  - family-names: Doe\n    given-names: Jane\n"


def _app_folder(root: Path, *, license_file: bool = True, repository: bool = True) -> Path:
    root.mkdir(parents=True)
    (root / "CITATION.cff").write_text(CFF + ("repository-code: https://github.com/example/toy\n" if repository else ""), encoding="utf-8")
    (root / "main.py").write_text("print('hi')\n", encoding="utf-8")
    if license_file:
        (root / "LICENSE").write_text("MIT\n", encoding="utf-8")
    return root


def test_a_folder_or_a_zip_with_no_git_is_taken_as_source_and_not_modified(tmp_path):
    import zipfile
    from wildintel_publisher.web.main import app
    folder = _app_folder(tmp_path / "toy")
    archive = tmp_path / "toy.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        for path in folder.rglob("*"):
            zf.write(path, Path("toy") / path.relative_to(folder))  # inside the only folder, as a release of GitHub is

    with TestClient(app) as client:
        for source in (str(folder), str(archive)):
            answer = client.post("/api/software/resolve-source", json={"path": source}).json()
            assert answer["status"] == "valid", answer
            work = Path(answer["workingDir"])
            assert work != folder and (work / "CITATION.cff").is_file() and (work / "main.py").is_file()
            # What the app writes goes to the copy, and the metadata is read from it: no .git, no problem.
            metadata = client.post("/api/camtrapdp/generate-metadata", json={"input_dir": str(work), "product_type": "software"})
            assert metadata.status_code == 200, metadata.text
            assert metadata.json()["title"] == "Toy tool" and metadata.json()["version"] == "1.2.0"
        assert not (folder / "metadata.json").exists()  # the folder of the user is never written to

        # What holds no CITATION.cff is refused with the reason, and a zip that is not one too.
        (tmp_path / "empty").mkdir()
        refused = client.post("/api/software/resolve-source", json={"path": str(tmp_path / "empty")}).json()
        assert refused["status"] == "invalid" and "CITATION.cff" in refused["error"]
        (tmp_path / "not.zip").write_text("no", encoding="utf-8")
        assert client.post("/api/software/resolve-source", json={"path": str(tmp_path / "not.zip")}).json()["status"] == "invalid"


def test_the_source_step_offers_the_checks_of_a_software_and_runs_them(tmp_path):
    import subprocess
    from wildintel_publisher.web.main import app
    folder = _app_folder(tmp_path / "toy", license_file=False, repository=False)

    with TestClient(app) as client:
        offered = client.get("/api/product/source-checks", params={"product_type": "software"}).json()
        assert [(c["id"], c["default"]) for c in offered] == [("release_tag", "must"), ("license_file", "warn"), ("repository_code", "warn")]

        def run() -> dict:
            ran = client.post("/api/product/run-source-checks", json={
                "product_type": "software", "input_dir": str(folder), "checks": ["release_tag", "license_file", "repository_code"],
            })
            assert ran.status_code == 200, ran.text
            return {r["check"]: r for r in ran.json()["results"]}

        # With no git history there is no tag to look for: the snapshot is the version.
        answers = run()
        assert answers["release_tag"]["ok"] is True
        assert (answers["license_file"]["ok"], answers["repository_code"]["ok"]) == (False, False)

        # With git, the tag of the version is looked for as 1.2.0 and as v1.2.0, and nothing is checked out.
        git = ["git", "-C", str(folder), "-c", "user.name=t", "-c", "user.email=t@example.org"]
        subprocess.run(["git", "-C", str(folder), "init", "-q"], check=True)
        subprocess.run([*git, "add", "."], check=True)
        subprocess.run([*git, "commit", "-qm", "first"], check=True)
        missing = run()["release_tag"]
        assert missing["ok"] is False and "v1.2.0" in missing["failures"][0]
        subprocess.run([*git, "tag", "v1.2.0"], check=True)
        assert run()["release_tag"]["ok"] is True
