"""/api/backup over real files: made on one computer and restored on another."""
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

from wildintel_publisher.shared import folders

ZIP = {"Content-Type": "application/zip"}
RECORD = "a" * 32
REPORT = "20261201-090000_validation_dona"


def _client() -> TestClient:
    from wildintel_publisher.web.main import app
    return TestClient(app)


def _computer(monkeypatch, root):
    """Points the app at the folders of a computer of its own."""
    from wildintel_publisher.entrypoints import config
    from wildintel_publisher.entrypoints.wiring import publications
    monkeypatch.setattr(folders, "DEFAULT_CONFIG_FILE", root / "settings.toml")
    monkeypatch.setattr(folders, "CONFIGS_DIR", root / "configs")
    monkeypatch.setattr(folders, "ACTIVE_CONFIG_POINTER", root / "active-config")
    monkeypatch.setattr(folders, "default_reports_dir", lambda: root / "reports")
    monkeypatch.setattr(config, "reports_dir", lambda: root / "reports")
    monkeypatch.setattr(publications, "publications_dir", lambda: root / "publications")


def _settings():
    from wildintel_publisher.entrypoints.wiring.settings import build_settings
    return build_settings()


def _record(source_path: str, title: str = "Lynx") -> dict:
    return {
        "id": RECORD, "product_type": "camtrapdp", "title": title, "sandbox": False,
        "source": {"kind": "local", "params": {"path": source_path}}, "changes": {}, "options": {},
        "versions": [{"version": "1.0", "targets": [{"repo": "zenodo", "id": "1"}]}],
        "created_at": "2026-12-01T00:00:00+00:00", "updated_at": "2026-12-01T00:00:00+00:00",
    }


def _fill(root, source_path: str):
    """Gives a computer a token, a folder of its own, a second config, a record and a report."""
    settings = _settings()
    mine = settings.load()
    mine.HFH.username, mine.HFH.token = "wildintel", "hf_secret"
    mine.S3.remotes[0].secret_key = "s3_secret"
    mine.GENERAL.sessions_dir = "/only/here/sessions"
    settings.save(mine)
    settings.create_config("Field work")
    (root / "publications").mkdir(parents=True)
    (root / "publications" / f"{RECORD}.json").write_text(json.dumps(_record(source_path)))
    (root / "reports").mkdir()
    (root / "reports" / f"{REPORT}.json").write_text(json.dumps(
        {"id": REPORT, "kind": "validation", "created_at": "2026-12-01T09:00:00+00:00", "entries": []}))


def _download(client, reports: bool) -> bytes:
    response = client.get("/api/backup/download", params={"reports": reports})
    assert response.status_code == 200, response.text
    assert "wildintel-publisher-backup-" in response.headers["content-disposition"]
    return response.content


def _zip(files: dict) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        for name, content in files.items():
            zf.writestr(name, json.dumps(content))
    return buffer.getvalue()


MANIFEST = {"format": "wildintel-publisher-backup", "version": 1}


def test_a_backup_moves_to_another_computer_without_its_secrets_or_folders(monkeypatch, tmp_path):
    with _client() as client:
        _computer(monkeypatch, tmp_path / "one")
        _fill(tmp_path / "one", "/nowhere/lynx")
        data = _download(client, reports=True)
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            everything = "".join(zf.read(name).decode() for name in zf.namelist())
        assert "hf_secret" not in everything and "s3_secret" not in everything and "/only/here" not in everything

        _computer(monkeypatch, tmp_path / "two")
        here = _settings().load()
        here.HFH.token = "other_token"
        _settings().save(here)

        contents = client.post("/api/backup/read", content=data, headers=ZIP).json()
        assert {(i["kind"], i["id"], i["here"]) for i in contents["items"]} == {
            ("configs", "default", True), ("configs", "field-work", False),
            ("publications", RECORD, False), ("reports", REPORT, False),
        }
        assert contents["missing_folders"] == [{"title": "Lynx", "path": "/nowhere/lynx"}]
        assert not (tmp_path / "two" / "publications").exists()

        done = client.post("/api/backup/restore", content=data, headers=ZIP).json()
        assert done["summary"]["configs"] == {"added": 1, "replaced": 0, "kept": 1}
        assert done["summary"]["publications"]["added"] == done["summary"]["reports"]["added"] == 1
        assert _settings().load().HFH.username is None
        assert [r["title"] for r in client.get("/api/publications").json()] == ["Lynx"]
        assert [r["id"] for r in client.get("/api/reports").json()] == [REPORT]

        done = client.post("/api/backup/restore", content=data, headers=ZIP, params={"replace": True}).json()
        assert done["summary"]["configs"] == {"added": 0, "replaced": 2, "kept": 0}
        restored = _settings().load()
        assert (restored.HFH.username, restored.HFH.token, restored.GENERAL.sessions_dir) == ("wildintel", "other_token", None)


def test_reports_only_go_when_asked(monkeypatch, tmp_path):
    _computer(monkeypatch, tmp_path / "one")
    _fill(tmp_path / "one", str(tmp_path))
    with _client() as client:
        contents = client.post("/api/backup/read", content=_download(client, reports=False), headers=ZIP).json()
    assert "reports" not in {i["kind"] for i in contents["items"]}
    assert contents["missing_folders"] == []


@pytest.mark.parametrize("data, why", [
    (b"not a zip", "not a backup"),
    (_zip({"publications/x.json": {}}), "not a backup"),
    (_zip({"manifest.json": {**MANIFEST, "version": 99}}), "newer version"),
    (_zip({"manifest.json": MANIFEST, "publications/../../settings.json": {}}), "not part of one"),
    (_zip({"manifest.json": MANIFEST, f"publications/{RECORD}.json": _record("/x"), "reports/zz.json": {"id": "zz"}}), "not valid"),
])
def test_what_cannot_be_restored_whole_changes_nothing(monkeypatch, tmp_path, data, why):
    _computer(monkeypatch, tmp_path)
    with _client() as client:
        response = client.post("/api/backup/restore", content=data, headers=ZIP)
    assert response.status_code == 422, response.text
    assert why in response.json()["detail"]
    assert not (tmp_path / "publications").exists()


def test_a_restoration_that_stops_half_way_is_undone(monkeypatch, tmp_path):
    from wildintel_publisher.modules.reports.infrastructure.report_files import ReportFiles
    with _client() as client:
        _computer(monkeypatch, tmp_path / "one")
        _fill(tmp_path / "one", str(tmp_path))
        data = _download(client, reports=True)

        _computer(monkeypatch, tmp_path / "two")
        settings = _settings()
        before_settings = settings.load()
        (tmp_path / "two" / "publications").mkdir()
        (tmp_path / "two" / "publications" / f"{RECORD}.json").write_text(json.dumps(_record("/x", "Mine")))

        def full_disk(self, report):
            raise OSError("No space left on device")
        monkeypatch.setattr(ReportFiles, "put", full_disk)

        response = client.post("/api/backup/restore", content=data, headers=ZIP, params={"replace": True})
        assert response.status_code == 422
        assert "Nothing was changed" in response.json()["detail"]
        assert settings.load() == before_settings
        assert [c.id for c in settings.list_configs()] == ["default"]
        assert [r["title"] for r in client.get("/api/publications").json()] == ["Mine"]
