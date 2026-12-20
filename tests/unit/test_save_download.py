"""#73: what a repository says of its files is not trusted."""
from unittest.mock import MagicMock, patch

import pytest

from wildintel_publisher.shared import downloads
from wildintel_publisher.shared.errors import RepositoryError

API = "https://zenodo.org/api"


def _answer():
    stream = MagicMock()
    stream.return_value.__enter__.return_value.iter_bytes.return_value = [b"data"]
    stream.return_value.__enter__.return_value.status_code = 200
    return stream


@pytest.mark.parametrize("name", ["../x", "/etc/x", "a/b", "..", ""])
def test_a_name_that_is_a_path_is_refused(tmp_path, name):
    with patch.object(downloads.httpx, "stream", _answer()) as stream, pytest.raises(RepositoryError):
        downloads.save_download(f"{API}/f", tmp_path, name, token="t", api_url=API, check=lambda r: None)
    stream.assert_not_called()


@pytest.mark.parametrize("url, sent", [(f"{API}/f", True), ("https://elsewhere.org/f", False), ("http://zenodo.org/api/f", False)])
def test_the_token_goes_only_to_the_repository(tmp_path, url, sent):
    with patch.object(downloads.httpx, "stream", _answer()) as stream:
        downloads.save_download(url, tmp_path, "a.txt", token="t", api_url=API, check=lambda r: None)

    assert ("Authorization" in stream.call_args.kwargs["headers"]) is sent
    assert [p.name for p in tmp_path.iterdir()] == ["a.txt"]
