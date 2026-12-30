"""#65: uploading again to a draft sends the files that changed since, such as a CITATION.cff patched with the identifiers of the
other repositories, and only those."""
import hashlib

import pytest

from wildintel_publisher.entrypoints import wiring
from wildintel_publisher.modules.repositories.b2share.application.use_cases import B2ShareUseCases
from wildintel_publisher.modules.repositories.zenodo.application.use_cases import ZenodoUseCases


class _Export:
    """The metadata of the product, with no file of it read."""

    def metadata(self, folder):
        return {"title": "t", "description": "d", "authors": [{"name": "A"}], "license": {"id": "cc-by-4.0"}, "version": "1.0"}

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class _Draft:
    """A draft that keeps what is put in it, and says the checksum of each file as the repository does."""

    def __init__(self):
        self.held: dict[str, bytes] = {}
        self.sent: list[str] = []
        self.deleted: list[str] = []

    def upload_file(self, *args):
        path = args[-1]
        self.held[path.name] = path.read_bytes()
        self.sent.append(path.name)

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class _Zenodo(_Draft):
    def _deposition(self, *args):
        return {
            "id": 1, "state": "unsubmitted", "submitted": False, "links": {"bucket": "b", "html": "h"}, "metadata": {},
            "files": [{"id": n, "filename": n, "checksum": hashlib.md5(c).hexdigest()} for n, c in self.held.items()],
        }

    create = get = update_metadata = _deposition


class _B2Share(_Draft):
    def _record(self, *args, **kwargs):
        return {"id": "r", "files": {"entries": {n: {"checksum": "md5:" + hashlib.md5(c).hexdigest()} for n, c in self.held.items()}}}

    get = create_draft = _record

    def delete_file(self, environment, token, record_id, name):
        del self.held[name]
        self.deleted.append(name)


@pytest.mark.parametrize("repo", ["zenodo", "b2share"])
def test_a_file_patched_after_the_first_upload_is_sent_again(repo, tmp_path):
    build = tmp_path / "build"
    build.mkdir()
    (build / "CITATION.cff").write_text("title: t\n", encoding="utf-8")
    (build / "README.md").write_text("readme", encoding="utf-8")
    if repo == "zenodo":
        real, api = wiring.build_zenodo(), _Zenodo()
        service = ZenodoUseCases(real._config, api, real._files, _Export(), None, {}, lambda message: None)
        kwargs = dict(token="x", environment="sandbox", communities=None, hfh_repo_id=None)
    else:
        real, api = wiring.build_b2share(), _B2Share()
        service = B2ShareUseCases(real._config, api, real._files, _Export(), None, {}, lambda message: None)
        kwargs = dict(token="x", environment="sandbox", community_id="c", hfh_repo_id=None)
    service.upload(build, **kwargs)
    api.sent.clear()
    (build / "CITATION.cff").write_text("title: t\nidentifiers: [10.9999/other]\n", encoding="utf-8")

    service.upload(build, **kwargs)

    assert api.sent == ["CITATION.cff"]
    assert api.held["CITATION.cff"] == (build / "CITATION.cff").read_bytes()
    assert api.deleted == (["CITATION.cff"] if repo == "b2share" else [])


class _Zenodo2(_Zenodo):
    def delete_file(self, environment, token, deposition_id, file_id):
        del self.held[file_id]
        self.deleted.append(file_id)


def _service(repo, api):
    if repo == "zenodo":
        real = wiring.build_zenodo()
        service = ZenodoUseCases(real._config, api, real._files, _Export(), None, {}, lambda message: None)
        return service, dict(token="x", environment="sandbox", communities=None, hfh_repo_id=None)
    real = wiring.build_b2share()
    service = B2ShareUseCases(real._config, api, real._files, _Export(), None, {}, lambda message: None)
    return service, dict(token="x", environment="sandbox", community_id="c", hfh_repo_id=None)


@pytest.mark.parametrize("repo", ["zenodo", "b2share"])
def test_a_file_that_is_no_longer_there_is_removed_from_the_draft(repo, tmp_path):
    (tmp_path / "old.zip").write_bytes(b"old")
    (tmp_path / "README.md").write_text("readme", encoding="utf-8")
    api = _Zenodo2() if repo == "zenodo" else _B2Share()
    service, kwargs = _service(repo, api)
    service.upload(tmp_path, **kwargs)
    (tmp_path / "old.zip").unlink()

    service.upload(tmp_path, **kwargs)

    assert sorted(api.held) == ["README.md"]


def test_a_new_version_on_b2share_loses_the_inherited_files_that_are_gone(tmp_path):
    (tmp_path / "README.md").write_text("readme", encoding="utf-8")

    class _Inherited(_B2Share):
        new_version = update_draft = _B2Share._record

    api = _Inherited()
    api.held["old.zip"] = b"of the version before"
    service, kwargs = _service("b2share", api)

    service.upload(tmp_path, existing_record_id="before", **kwargs)

    assert sorted(api.held) == ["README.md"]


def test_a_reused_b2share_draft_takes_the_metadata_of_now_and_keeps_its_doi(tmp_path):
    (tmp_path / "README.md").write_text("readme", encoding="utf-8")
    sent = []

    class _Kept(_B2Share):
        def _record(self, *args, **kwargs):
            return {**_B2Share._record(self), "pids": {"doi": {"identifier": "10.1/x"}}}

        get = create_draft = _record

        def update_draft(self, environment, token, record_id, body):
            sent.append(body)
            return self._record()

    service, kwargs = _service("b2share", _Kept())
    service.upload(tmp_path, **kwargs)

    service.upload(tmp_path, **kwargs)

    assert [(b["metadata"]["title"], b["pids"]) for b in sent] == [("t", {"doi": {"identifier": "10.1/x"}})]


@pytest.mark.parametrize("repo", ["zenodo", "b2share"])
def test_retrying_a_cut_upload_goes_on_with_the_same_draft(repo, tmp_path):
    (tmp_path / "README.md").write_text("readme", encoding="utf-8")
    made = []

    class _Cut(_Zenodo2 if repo == "zenodo" else _B2Share):
        cut = True

        def upload_file(self, *args):
            if self.cut:
                raise RuntimeError("connection lost")
            super().upload_file(*args)

        def create(self, *args, **kwargs):
            made.append("draft")
            return self._deposition() if repo == "zenodo" else self._record()

        create_draft = create

    api = _Cut()
    service, kwargs = _service(repo, api)
    with pytest.raises(RuntimeError, match="connection lost"):
        service.upload(tmp_path, **kwargs)
    with pytest.raises(RuntimeError, match="did not finish"):
        service.release(tmp_path, token="x")
    api.cut = False

    record = service.upload(tmp_path, **kwargs)

    assert made == ["draft"] and sorted(api.held) == ["README.md"] and "uploaded" not in record


def test_a_b2share_draft_cut_before_joining_the_community_asks_again(tmp_path):
    (tmp_path / "README.md").write_text("readme", encoding="utf-8")
    asked = []

    class _Refusing(_B2Share):
        def request_review(self, environment, token, record_id, community_id):
            asked.append(record_id)
            if len(asked) == 1:
                raise RuntimeError("connection lost")

    service, kwargs = _service("b2share", _Refusing())
    with pytest.raises(RuntimeError, match="connection lost"):
        service.upload(tmp_path, **kwargs)

    service.upload(tmp_path, **kwargs)
    service.upload(tmp_path, **kwargs)

    assert asked == ["r", "r"]


@pytest.mark.parametrize("repo", ["zenodo", "b2share"])
def test_a_draft_cut_while_being_uploaded_again_is_not_released(repo, tmp_path):
    (tmp_path / "README.md").write_text("readme", encoding="utf-8")

    class _Cut(_Zenodo2 if repo == "zenodo" else _B2Share):
        cut = False

        def upload_file(self, *args):
            if self.cut:
                raise RuntimeError("connection lost")
            super().upload_file(*args)

    api = _Cut()
    service, kwargs = _service(repo, api)
    service.upload(tmp_path, **kwargs)
    (tmp_path / "README.md").write_text("changed", encoding="utf-8")
    api.cut = True
    with pytest.raises(RuntimeError, match="connection lost"):
        service.upload(tmp_path, **kwargs)

    with pytest.raises(RuntimeError, match="did not finish"):
        service.release(tmp_path, token="x")


def test_a_refused_second_request_to_join_does_not_stop_the_retries(tmp_path):
    (tmp_path / "README.md").write_text("readme", encoding="utf-8")

    class _Refusing(_B2Share):
        def request_review(self, *args):
            raise RuntimeError("already requested")

    service, kwargs = _service("b2share", _Refusing())
    with pytest.raises(RuntimeError, match="already requested"):
        service.upload(tmp_path, **kwargs)

    record = service.upload(tmp_path, **kwargs)

    assert "uploaded" not in record and record["review_requested"] is False
