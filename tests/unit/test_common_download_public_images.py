"""Unit tests for services.common.download_public_images — media.csv's
filePath can be either an absolute http(s) URL (as delivered by Trapper, or
by an already-published Camtrap DP fetched via a public URL) or a path
relative to input_dir (an already-local, self-contained Camtrap DP package —
the same convention write_local_zip's own generated media.csv uses, e.g.
examples/camtrapdp/basic)."""
import csv
import threading
import pytest
from pathlib import Path
from unittest.mock import patch

import httpx

from wildintel_publisher.modules.products.infrastructure.common import _image_bucket, download_public_images


def _write_media_csv(output_dir: Path, *, file_path: str, file_name: str = "m1.jpg") -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "media.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["mediaID", "filePath", "fileName"])
        writer.writeheader()
        writer.writerow({"mediaID": "m1", "filePath": file_path, "fileName": file_name})


class _FakeResponse:
    def __init__(self, content: bytes):
        self.content = content

    def raise_for_status(self):
        pass


def test_download_public_images_fetches_absolute_urls_over_http(tmp_path):
    output_dir = tmp_path / "output"
    input_dir = tmp_path / "input"
    _write_media_csv(output_dir, file_path="https://trapper.example/m1.jpg?rt=tok1")

    with patch("httpx.Client.get", return_value=_FakeResponse(b"remote-bytes")) as mock_get:
        download_public_images(output_dir, input_dir=input_dir)

    mock_get.assert_called_once_with("https://trapper.example/m1.jpg?rt=tok1")
    assert (output_dir / "images" / _image_bucket("m1.jpg") / "m1.jpg").read_bytes() == b"remote-bytes"


def test_download_public_images_copies_relative_filepath_from_input_dir(tmp_path):
    """A locally-sourced, already self-contained Camtrap DP package (see
    examples/camtrapdp/basic) uses filePath values relative to its own directory
    instead of a downloadable URL — mirror mode must copy these, not try to
    fetch them over HTTP (which used to fail for every row, silently
    degrading to link-mode-like behavior)."""
    output_dir = tmp_path / "output"
    input_dir = tmp_path / "input"
    (input_dir / "images").mkdir(parents=True)
    (input_dir / "images" / "m1.jpg").write_bytes(b"local-bytes")
    _write_media_csv(output_dir, file_path="images/m1.jpg")

    with patch("httpx.Client.get") as mock_get:
        download_public_images(output_dir, input_dir=input_dir)

    mock_get.assert_not_called()
    assert (output_dir / "images" / _image_bucket("m1.jpg") / "m1.jpg").read_bytes() == b"local-bytes"


def test_download_public_images_reports_a_missing_local_file_as_failed(tmp_path):
    output_dir = tmp_path / "output"
    input_dir = tmp_path / "input"
    _write_media_csv(output_dir, file_path="images/missing.jpg", file_name="missing.jpg")

    download_public_images(output_dir, input_dir=input_dir)  # must not raise

    assert not (output_dir / "images" / _image_bucket("missing.jpg") / "missing.jpg").exists()


def test_download_public_images_skips_files_already_present_in_destination(tmp_path):
    output_dir = tmp_path / "output"
    input_dir = tmp_path / "input"
    bucket_dir = output_dir / "images" / _image_bucket("m1.jpg")
    bucket_dir.mkdir(parents=True)
    (bucket_dir / "m1.jpg").write_bytes(b"already-there")
    _write_media_csv(output_dir, file_path="https://trapper.example/m1.jpg?rt=tok1")

    with patch("httpx.Client.get") as mock_get:
        download_public_images(output_dir, input_dir=input_dir)

    mock_get.assert_not_called()
    assert (bucket_dir / "m1.jpg").read_bytes() == b"already-there"


def test_download_public_images_populates_and_uses_the_cache_dir_on_a_miss(tmp_path):
    """cache_dir absent from disk: fetches for real (once) and leaves a copy
    in BOTH the cache and the repo's own destination — see
    services.publish_orchestrator, the only real caller: this is what lets
    a second repo in the same publish reuse it without a second fetch."""
    output_dir = tmp_path / "output"
    input_dir = tmp_path / "input"
    cache_dir = tmp_path / "media-cache"
    _write_media_csv(output_dir, file_path="https://trapper.example/m1.jpg?rt=tok1")

    with patch("httpx.Client.get", return_value=_FakeResponse(b"remote-bytes")) as mock_get:
        download_public_images(output_dir, input_dir=input_dir, cache_dir=cache_dir)

    mock_get.assert_called_once()
    bucket = _image_bucket("m1.jpg")
    assert (output_dir / "images" / bucket / "m1.jpg").read_bytes() == b"remote-bytes"
    assert (cache_dir / bucket / "m1.jpg").read_bytes() == b"remote-bytes"


def test_download_public_images_reuses_a_cache_hit_without_touching_the_network(tmp_path):
    """The scenario a shared session-wide cache exists for: repo #2 in a
    multi-repo publish finds repo #1's own already-fetched file in the
    shared cache and just copies it — no second network round-trip."""
    output_dir = tmp_path / "output"
    input_dir = tmp_path / "input"
    cache_dir = tmp_path / "media-cache"
    bucket = _image_bucket("m1.jpg")
    (cache_dir / bucket).mkdir(parents=True)
    (cache_dir / bucket / "m1.jpg").write_bytes(b"cached-bytes")
    _write_media_csv(output_dir, file_path="https://trapper.example/m1.jpg?rt=tok1")

    with patch("httpx.Client.get") as mock_get:
        download_public_images(output_dir, input_dir=input_dir, cache_dir=cache_dir)

    mock_get.assert_not_called()
    assert (output_dir / "images" / bucket / "m1.jpg").read_bytes() == b"cached-bytes"


def test_download_public_images_links_from_the_cache_instead_of_duplicating_disk_space(tmp_path):
    """A repo's own copy out of the cache (on both a hit and a miss) is a
    hard link, not a real copy — same file, no duplicated disk space, no
    extra I/O per repo that reuses it. Safe against a later per-repo resize
    (fit_images_to_size) because THAT function writes to a temp file and
    swaps it in, never reopening/overwriting a shared inode directly — see
    its own dedicated regression test in test_common_fit_images_to_size.py."""
    output_dir = tmp_path / "output"
    input_dir = tmp_path / "input"
    cache_dir = tmp_path / "media-cache"
    bucket = _image_bucket("m1.jpg")
    (cache_dir / bucket).mkdir(parents=True)
    (cache_dir / bucket / "m1.jpg").write_bytes(b"cached-bytes")
    _write_media_csv(output_dir, file_path="https://trapper.example/m1.jpg?rt=tok1")

    with patch("httpx.Client.get"):
        download_public_images(output_dir, input_dir=input_dir, cache_dir=cache_dir)

    destination = output_dir / "images" / bucket / "m1.jpg"
    cache_file = cache_dir / bucket / "m1.jpg"
    assert destination.stat().st_ino == cache_file.stat().st_ino
    assert cache_file.stat().st_nlink == 2


def test_download_public_images_copies_relative_filepath_into_cache_too(tmp_path):
    """The local-copy branch (filePath relative to input_dir) also feeds the
    cache, not just the http(s) branch."""
    output_dir = tmp_path / "output"
    input_dir = tmp_path / "input"
    cache_dir = tmp_path / "media-cache"
    (input_dir / "images").mkdir(parents=True)
    (input_dir / "images" / "m1.jpg").write_bytes(b"local-bytes")
    _write_media_csv(output_dir, file_path="images/m1.jpg")

    download_public_images(output_dir, input_dir=input_dir, cache_dir=cache_dir)

    bucket = _image_bucket("m1.jpg")
    assert (cache_dir / bucket / "m1.jpg").read_bytes() == b"local-bytes"
    assert (output_dir / "images" / bucket / "m1.jpg").read_bytes() == b"local-bytes"


def _write_media_csv_rows(output_dir: Path, names: list[str]) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    with (output_dir / "media.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["mediaID", "filePath", "fileName"])
        writer.writeheader()
        for name in names:
            writer.writerow({"mediaID": name, "filePath": f"https://trapper.example/{name}", "fileName": name})


def test_download_public_images_downloads_several_files_in_parallel(tmp_path):
    output_dir = tmp_path / "output"
    names = [f"m{i}.jpg" for i in range(8)]
    _write_media_csv_rows(output_dir, names)
    # Every call waits at the barrier until 4 are in flight at once — only
    # possible if the downloads really run concurrently (a sequential loop
    # would hit the barrier timeout).
    barrier = threading.Barrier(4, timeout=5)

    def fake_get(self, url):
        barrier.wait()
        return _FakeResponse(url.encode())

    with patch("httpx.Client.get", new=fake_get):
        result = download_public_images(output_dir, input_dir=tmp_path / "input", workers=4)

    assert result["failures"] == []
    for name in names:
        assert (output_dir / "images" / _image_bucket(name) / name).read_bytes() == f"https://trapper.example/{name}".encode()


def test_download_public_images_one_worker_still_works_and_reports_failures(tmp_path):
    output_dir = tmp_path / "output"
    _write_media_csv_rows(output_dir, ["a.jpg", "b.jpg", "c.jpg"])

    def fake_get(self, url):
        if url.endswith("b.jpg"):
            raise httpx.ConnectError("boom")
        return _FakeResponse(b"ok")

    with patch("httpx.Client.get", new=fake_get):
        result = download_public_images(output_dir, input_dir=tmp_path / "input", workers=1, retry_attempts=1)

    assert [name for name, _ in result["failures"]] == ["b.jpg"]
    assert (output_dir / "images" / _image_bucket("a.jpg") / "a.jpg").is_file()
    assert (output_dir / "images" / _image_bucket("c.jpg") / "c.jpg").is_file()


def test_download_public_images_fetches_a_repeated_filename_only_once(tmp_path):
    output_dir = tmp_path / "output"
    _write_media_csv_rows(output_dir, ["dup.jpg", "dup.jpg"])

    with patch("httpx.Client.get", return_value=_FakeResponse(b"x")) as mock_get:
        download_public_images(output_dir, input_dir=tmp_path / "input", workers=4)

    assert mock_get.call_count == 1


@pytest.mark.parametrize("file_path, file_name", [
    ("../secret.txt", "a.jpg"), ("{outside}", "a.jpg"), ("link.jpg", "a.jpg"),
    ("a.jpg", "../escaped.jpg"), ("a.jpg", "{outside}"), ("a.jpg", ".."),
])
def test_a_row_that_leads_outside_its_folders_is_refused(tmp_path, file_path, file_name):
    """#67: media.csv may come from a URL or a repository of a third party."""
    dataset, output = tmp_path / "dataset", tmp_path / "out" / "package"
    dataset.mkdir()
    output.mkdir(parents=True)
    (dataset / "a.jpg").write_bytes(b"image")
    secret = tmp_path / "secret.txt"
    secret.write_text("secret", encoding="utf-8")
    (dataset / "link.jpg").symlink_to(secret)
    file_path, file_name = file_path.format(outside=secret), file_name.format(outside=tmp_path / "escaped.jpg")
    (output / "media.csv").write_text(f"mediaID,filePath,fileName\n1,{file_path},{file_name}\n", encoding="utf-8")

    result = download_public_images(output, input_dir=dataset)

    assert len(result["failures"]) == 1
    assert [p for p in (output / "images").rglob("*") if p.is_file()] == []
    assert not (tmp_path / "escaped.jpg").exists() and not (tmp_path / "out" / "escaped.jpg").exists()
    assert secret.read_text(encoding="utf-8") == "secret"
def test_a_download_cut_short_leaves_no_file_to_be_taken_as_complete(tmp_path):
    (tmp_path / "a.jpg").write_bytes(b"whole image")
    output = tmp_path / "package"
    output.mkdir()
    (output / "media.csv").write_text("mediaID,filePath,fileName\n1,a.jpg,a.jpg\n", encoding="utf-8")

    def cut_short(source, destination):
        Path(destination).write_bytes(b"who")
        raise KeyboardInterrupt

    with patch("shutil.copy2", side_effect=cut_short), pytest.raises(KeyboardInterrupt):
        download_public_images(output, input_dir=tmp_path)

    assert [p for p in (output / "images").rglob("*") if p.is_file()] == []
