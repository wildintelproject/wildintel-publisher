"""Unit tests for the /api/gbif/* endpoints — gbif_service's GBIF Registry
API calls are mocked out (no real network), but settings.toml reads/writes
go through the real wildintel_publisher.entrypoints.config machinery, isolated to a
throwaway HOME by conftest.py.

Unlike HFH/Zenodo/B2SHARE there's no /api/gbif/publish endpoint: GBIF never
uploads anything of its own, so registering a dataset only happens as part
of a multi-repo publish (see services.publish_orchestrator) — covered by
test_publish_orchestrator.py, not here."""
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from wildintel_publisher.entrypoints import config

def _client() -> TestClient:
    from wildintel_publisher.web.main import app
    return TestClient(app)


@pytest.fixture(autouse=True)
def _reset_gbif_config():
    """Resets settings.toml to fresh defaults before each test — several
    tests here save real GBIF credentials, and without this it'd leak into
    whichever test runs next."""
    from dynaconf import loaders
    from wildintel_publisher.entrypoints.config import DEFAULT_CONFIG_FILE, Settings
    loaders.toml_loader.write(str(DEFAULT_CONFIG_FILE), Settings().model_dump(mode="json"), merge=False)
    yield


def test_get_config_defaults_to_sandbox_and_no_credentials_when_unset():
    response = _client().get("/api/gbif/config")
    assert response.status_code == 200
    body = response.json()
    assert body["environment"] == "sandbox"
    assert body["publishing_organization_key"] is None
    assert body["installation_key"] is None
    assert body["registry_language"] == "eng"
    assert body["has_credentials"] is False


def test_test_credentials_success_saves_config():
    fake_response = MagicMock(status_code=200)
    with patch("wildintel_publisher.modules.repositories.gbif.infrastructure.registry_api.httpx.get", return_value=fake_response) as mock_get:
        response = _client().post("/api/gbif/test-credentials", json={
            "username": "alice", "password": "s3cret", "environment": "production",
        })
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert mock_get.call_args.kwargs["auth"] == ("alice", "s3cret")
    assert "api.gbif.org" in mock_get.call_args.args[0]

    config_response = _client().get("/api/gbif/config")
    body = config_response.json()
    assert body["environment"] == "production"
    assert body["has_credentials"] is True


def test_test_credentials_defaults_to_sandbox_host():
    fake_response = MagicMock(status_code=200)
    with patch("wildintel_publisher.modules.repositories.gbif.infrastructure.registry_api.httpx.get", return_value=fake_response) as mock_get:
        response = _client().post("/api/gbif/test-credentials", json={"username": "alice", "password": "s3cret"})
    assert response.status_code == 200
    assert "api.gbif-test.org" in mock_get.call_args.args[0]


def test_test_credentials_reports_400_when_nothing_saved():
    response = _client().post("/api/gbif/test-credentials", json={})
    assert response.status_code == 400


def test_test_credentials_maps_invalid_credentials_to_401():
    fake_response = MagicMock(status_code=401)
    with patch("wildintel_publisher.modules.repositories.gbif.infrastructure.registry_api.httpx.get", return_value=fake_response):
        response = _client().post("/api/gbif/test-credentials", json={"username": "alice", "password": "bad"})
    assert response.status_code == 401


def test_test_credentials_maps_unexpected_server_error_to_502():
    """A non-auth HTTP error (e.g. a 500 during a GBIF outage) must not be
    reported as 'incorrect credentials' — it's a different problem the user
    can't fix by retyping the password."""
    fake_response = MagicMock(status_code=500)
    with patch("wildintel_publisher.modules.repositories.gbif.infrastructure.registry_api.httpx.get", return_value=fake_response):
        response = _client().post("/api/gbif/test-credentials", json={"username": "alice", "password": "s3cret"})
    assert response.status_code == 502


def test_test_credentials_maps_network_error_to_502():
    with patch("wildintel_publisher.modules.repositories.gbif.infrastructure.registry_api.httpx.get", side_effect=RuntimeError("connection refused")):
        response = _client().post("/api/gbif/test-credentials", json={"username": "alice", "password": "s3cret"})
    assert response.status_code == 502


def test_test_credentials_falls_back_to_saved_credentials_when_blank():
    fake_response = MagicMock(status_code=200)
    with patch("wildintel_publisher.modules.repositories.gbif.infrastructure.registry_api.httpx.get", return_value=fake_response):
        _client().post("/api/gbif/test-credentials", json={"username": "alice", "password": "s3cret"})

    with patch("wildintel_publisher.modules.repositories.gbif.infrastructure.registry_api.httpx.get", return_value=fake_response) as mock_get:
        response = _client().post("/api/gbif/test-credentials", json={})
    assert response.status_code == 200
    assert mock_get.call_args.kwargs["auth"] == ("alice", "s3cret")


def test_validate_archive_returns_ok_for_a_valid_camtrap_dp_zip():
    with patch("wildintel_publisher.modules.repositories.gbif.infrastructure.files.DownloadedArchive.media_paths", return_value=[]) as mock_validate:
        response = _client().post("/api/gbif/validate-archive", json={
            "archive_url": "https://huggingface.co/datasets/alice/dataset/resolve/main/camtrapdp-remote.zip",
        })
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    mock_validate.assert_called_once_with(
        "https://huggingface.co/datasets/alice/dataset/resolve/main/camtrapdp-remote.zip",
    )


def test_validate_archive_maps_a_validation_failure_to_400():
    with patch(
        "wildintel_publisher.modules.repositories.gbif.application.use_cases.GBIFUseCases.validate_archive",
        side_effect=RuntimeError("is not a valid zip archive"),
    ):
        response = _client().post("/api/gbif/validate-archive", json={
            "archive_url": "https://huggingface.co/datasets/alice/dataset/resolve/main/datapackage.json",
        })
    assert response.status_code == 400
    assert "not a valid zip archive" in response.json()["detail"]


def test_installations_returns_the_configured_list():
    response = _client().get("/api/gbif/installations")

    assert response.status_code == 200
    wildintel = next(i for i in response.json() if i["title"] == "WildINTEL")
    assert wildintel["sandbox_installation_key"] == "9970e64a-f762-11e1-a439-00145eb45e9a"
    assert wildintel["production_installation_key"] is None


def test_organization_datasets_returns_the_results():
    fake_datasets = [{"key": "uuid-1", "title": "Dataset One"}, {"key": "uuid-2", "title": "Dataset Two"}]
    with patch("wildintel_publisher.modules.repositories.gbif.application.use_cases.GBIFUseCases.search_organization_datasets", return_value=fake_datasets) as mock_search:
        response = _client().post("/api/gbif/organization-datasets", json={
            "organization_key": "org-1", "environment": "sandbox",
        })
    assert response.status_code == 200
    assert response.json() == fake_datasets
    mock_search.assert_called_once_with("org-1", "sandbox")


@pytest.mark.parametrize("path, body", [
    ("/api/gbif/organization-datasets", {"organization_key": "org-1"}),
    ("/api/gbif/config", {}),
    ("/api/zenodo/depositions", {}),
    ("/api/b2share/records", {}),
])
def test_an_unknown_environment_is_rejected_before_anything_runs(path, body):
    # Saved in settings.toml, it would leave the configuration unreadable.
    response = _client().post(path, json={**body, "environment": "staging"})

    assert response.status_code in (404, 405, 422)
    assert config.load_settings().GBIF.environment in ("sandbox", "production")


def test_sync_doi_success(tmp_path):
    with (
        patch("wildintel_publisher.modules.repositories.gbif.application.use_cases.GBIFUseCases.sync_doi", return_value="10.21373/eet8jz") as mock_sync,
        patch("wildintel_publisher.modules.repositories.gbif.infrastructure.files.upload_file") as mock_upload_file,
    ):
        response = _client().post("/api/gbif/sync-doi", json={
            "gbif_output_dir": str(tmp_path / "gbif"),
            "hfh_output_dir": str(tmp_path / "hfh"),
            "hfh_repo_id": "alice/dataset",
            "hfh_token": "hf_x",
        })

    assert response.status_code == 200
    assert response.json() == {"doi": "10.21373/eet8jz", "repo_url": "https://huggingface.co/datasets/alice/dataset"}
    mock_sync.assert_called_once_with(
        gbif_output_dir=tmp_path / "gbif", hfh_output_dir=tmp_path / "hfh",
        checksums_path=tmp_path / "hfh" / "checksums-sha256.txt",
    )
    mock_upload_file.assert_not_called()  # no CITATION.cff/checksums exist under tmp_path in this test


def test_sync_doi_uploads_the_changed_files_when_present(tmp_path):
    hfh_output_dir = tmp_path / "hfh"
    hfh_output_dir.mkdir()
    (hfh_output_dir / "CITATION.cff").write_text("cff", encoding="utf-8")
    (hfh_output_dir / "README.md").write_text("readme", encoding="utf-8")
    (hfh_output_dir / "checksums-sha256.txt").write_text("sums", encoding="utf-8")

    with (
        patch("wildintel_publisher.modules.repositories.gbif.application.use_cases.GBIFUseCases.sync_doi", return_value="10.21373/eet8jz"),
        patch("wildintel_publisher.modules.repositories.gbif.infrastructure.files.upload_file") as mock_upload_file,
    ):
        response = _client().post("/api/gbif/sync-doi", json={
            "gbif_output_dir": str(tmp_path / "gbif"),
            "hfh_output_dir": str(hfh_output_dir),
            "hfh_repo_id": "alice/dataset",
            "hfh_token": "hf_x",
        })

    assert response.status_code == 200
    assert mock_upload_file.call_count == 3
    uploaded_names = {call.kwargs["path_in_repo"] for call in mock_upload_file.call_args_list}
    assert uploaded_names == {"CITATION.cff", "README.md", "checksums-sha256.txt"}


def test_sync_doi_maps_runtime_error_to_400(tmp_path):
    with patch("wildintel_publisher.modules.repositories.gbif.application.use_cases.GBIFUseCases.sync_doi", side_effect=RuntimeError("has no DOI")):
        response = _client().post("/api/gbif/sync-doi", json={
            "gbif_output_dir": str(tmp_path / "gbif"),
            "hfh_output_dir": str(tmp_path / "hfh"),
            "hfh_repo_id": "alice/dataset",
            "hfh_token": "hf_x",
        })

    assert response.status_code == 400
    assert "has no doi" in response.json()["detail"].lower()


def test_sync_doi_requires_hfh_token_when_none_saved(tmp_path):
    response = _client().post("/api/gbif/sync-doi", json={
        "gbif_output_dir": str(tmp_path / "gbif"),
        "hfh_output_dir": str(tmp_path / "hfh"),
        "hfh_repo_id": "alice/dataset",
    })

    assert response.status_code == 400
