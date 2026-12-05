"""A Camtrap DP from Agouti: the export is asked for, waited for and downloaded, and the key goes nowhere else."""
import io
import json
import zipfile
from pathlib import Path

import httpx
import pytest

from wildintel_publisher.modules.sources.application.agouti import AgoutiUseCases
from wildintel_publisher.modules.sources.domain.naming import agouti_slug
from wildintel_publisher.modules.sources.domain.ports import AgoutiConfig, AgoutiConnection, AgoutiExport
from wildintel_publisher.modules.sources.infrastructure.agouti_api import HttpAgoutiGateway
from wildintel_publisher.modules.sources.infrastructure.source_files import DiskSourceFiles
from wildintel_publisher.shared.errors import BadCredentials, MissingCredentials, SourceError

CONNECTION = AgoutiConnection("https://api.agouti.eu", "pk_secret")


class Config(AgoutiConfig):
    def __init__(self, key="saved-key", environment=None, timeout=100.0):
        self.key, self.environment, self.timeout, self.saved = key, environment, timeout, []

    def connection(self):
        return AgoutiConnection("https://api.agouti.eu", self.key)

    def environment_key(self):
        return self.environment

    def save_connection(self, connection):
        self.saved.append(connection)

    def export_timeout_seconds(self):
        return self.timeout


class Package:
    def __init__(self, valid=True):
        self.valid = valid

    def root(self, directory):
        return directory

    def decompress(self, directory):
        pass

    def validate(self, directory):
        if not self.valid:
            raise SourceError("not a Camtrap DP")


def _zip() -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as zf:
        zf.writestr("datapackage.json", "{}")
    return out.getvalue()


class Agouti:
    """The API as its reference describes it."""

    def __init__(self, *, polls=1, pending=(), error=None, redirect=False):
        self.polls, self.pending, self.error, self.redirect = polls, list(pending), error, redirect
        self.requests: list[httpx.Request] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        if request.url.host == "files.example.org":
            return httpx.Response(200, content=_zip())
        path = request.url.path
        if path == "/v1/me/projects":
            return httpx.Response(200, json=[{"id": "p1", "name": "Doñana", "createdAt": "x"}, {"id": "p2"}])
        if path.endswith("/exports") and request.method == "GET":
            return httpx.Response(200, json=self.pending)
        if path.endswith("/exports"):
            return httpx.Response(202, json={"id": "e1", "status": "?"})
        if path.endswith("/archive"):
            if self.redirect:
                return httpx.Response(302, headers={"location": "https://files.example.org/e.zip"})
            return httpx.Response(200, content=_zip())
        self.polls -= 1
        done = self.polls <= 0
        return httpx.Response(200, json={
            "id": path.rsplit("/", 1)[-1], "completedAt": "2026-01-01T00:00:00Z" if done else None,
            "error": self.error,
        })


def _use_cases(agouti, config=None, package=None):
    seconds = iter(range(0, 10_000, 30))
    return AgoutiUseCases(
        HttpAgoutiGateway(httpx.MockTransport(agouti)), config or Config(), DiskSourceFiles(), package or Package(),
        tasks=None, say=lambda text: None, wait=lambda s: None, clock=lambda: next(seconds),
    )


def test_the_projects_are_listed_by_name_or_else_by_id():
    assert _use_cases(Agouti()).list_projects(CONNECTION) == [{"id": "p1", "name": "Doñana"}, {"id": "p2", "name": "p2"}]


def test_a_package_is_asked_for_waited_for_and_extracted(tmp_path):
    agouti = Agouti(polls=3)

    path = _use_cases(agouti).fetch_package(CONNECTION, "p1", tmp_path)

    assert path == tmp_path / "agouti-p1"
    assert json.loads((path / "datapackage.json").read_text()) == {}
    assert [r.method for r in agouti.requests].count("POST") == 1
    assert all(r.headers["x-api-key"] == "pk_secret" for r in agouti.requests)


def test_what_is_already_there_is_reused_without_the_network(tmp_path):
    _use_cases(Agouti()).fetch_package(CONNECTION, "p1", tmp_path)
    agouti = Agouti()

    _use_cases(agouti).fetch_package(CONNECTION, "p1", tmp_path)

    assert agouti.requests == []


def test_an_export_still_being_prepared_is_waited_for_instead_of_asking_for_another(tmp_path):
    agouti = Agouti(pending=[{"id": "old", "completedAt": None}])

    _use_cases(agouti).fetch_package(CONNECTION, "p1", tmp_path)

    assert "POST" not in [r.method for r in agouti.requests]
    assert any(r.url.path.endswith("/exports/old/archive") for r in agouti.requests)


def test_the_key_is_not_sent_where_the_file_is_kept(tmp_path):
    agouti = Agouti(redirect=True)

    _use_cases(agouti).fetch_package(CONNECTION, "p1", tmp_path)

    elsewhere = [r for r in agouti.requests if r.url.host == "files.example.org"]
    assert elsewhere and "x-api-key" not in elsewhere[0].headers


@pytest.mark.parametrize("agouti, message", [
    (Agouti(error="disk full"), "disk full"),
    (Agouti(polls=1000), "still preparing"),
])
def test_an_export_that_fails_or_takes_too_long_says_so(tmp_path, agouti, message):
    with pytest.raises(SourceError, match=message):
        _use_cases(agouti).fetch_package(CONNECTION, "p1", tmp_path)


def test_a_package_that_is_not_valid_is_not_kept(tmp_path):
    with pytest.raises(SourceError):
        _use_cases(Agouti(), package=Package(valid=False)).fetch_package(CONNECTION, "p1", tmp_path)

    assert not (tmp_path / "agouti-p1").exists()


def test_a_refused_key_says_so():
    gateway = HttpAgoutiGateway(httpx.MockTransport(lambda r: httpx.Response(401)))

    with pytest.raises(BadCredentials):
        gateway.projects(CONNECTION)


def test_the_saved_key_is_only_used_with_the_saved_address():
    use_cases = _use_cases(Agouti())

    assert use_cases.resolve_connection(None, None).api_key == "saved-key"
    assert use_cases.resolve_connection("https://api.agouti.eu/", None).api_key == "saved-key"
    with pytest.raises(MissingCredentials):
        use_cases.resolve_connection("https://somewhere.example.org", None)


def test_the_key_of_the_environment_is_used_when_none_is_saved():
    use_cases = _use_cases(Agouti(), config=Config(key=None, environment="env-key"))

    assert use_cases.resolve_connection(None, None).api_key == "env-key"
    assert use_cases.connection_defaults() == {"base_url": "https://api.agouti.eu", "has_api_key": True}


def test_the_folder_of_a_project_is_never_a_path():
    assert agouti_slug("../../etc") == "agouti--etc"
    assert Path(agouti_slug("a/b")).name == agouti_slug("a/b")


def test_the_web_refuses_a_project_id_that_is_a_path_and_hides_the_key():
    from fastapi.testclient import TestClient

    from wildintel_publisher.web.main import app

    client = TestClient(app)

    assert client.post("/api/agouti/download", json={"project_id": "../x", "api_key": "k"}).status_code == 422
    assert set(client.get("/api/agouti/config").json()) == {"base_url", "has_api_key"}
