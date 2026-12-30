"""What the Hub cannot say is an error, not a "there is none"."""
import httpx
import pytest
from huggingface_hub.errors import HfHubHTTPError, RepositoryNotFoundError

from wildintel_publisher.modules.repositories.hfh.infrastructure import hub
from wildintel_publisher.shared.errors import BadCredentials, RepositoryError


def _failing(monkeypatch, error_type, status):
    response = httpx.Response(status, request=httpx.Request("GET", "https://huggingface.co/api"))

    def fail(*args, **kwargs):
        raise error_type("no", response=response)

    for name in ("repo_info", "list_repo_refs"):
        monkeypatch.setattr(hub.HfApi, name, fail)


def test_a_repository_that_is_not_there_has_no_versions(monkeypatch):
    _failing(monkeypatch, RepositoryNotFoundError, 404)

    assert hub.HuggingFaceHub().repo_exists("o/r", "t") is False
    assert hub.HuggingFaceHub().tags("o/r", "t") == []


@pytest.mark.parametrize("call", ["repo_exists", "tags"])
def test_an_error_of_the_hub_is_not_taken_as_there_is_none(monkeypatch, call):
    _failing(monkeypatch, HfHubHTTPError, 503)

    with pytest.raises(RepositoryError):
        getattr(hub.HuggingFaceHub(), call)("o/r", "t")


@pytest.mark.parametrize("call", ["repo_exists", "tags"])
def test_a_token_that_is_not_valid_is_told(monkeypatch, call):
    _failing(monkeypatch, RepositoryNotFoundError, 401)

    with pytest.raises(BadCredentials):
        getattr(hub.HuggingFaceHub(), call)("o/r", "bad")
    assert getattr(hub.HuggingFaceHub(), call)("o/r", None) in (False, [])
