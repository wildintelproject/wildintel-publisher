"""Integration tests for 'b2share prepare/upload/release/sync-pid' — the
B2SHARE REST API and image downloads are mocked out (no real network).

'b2share prepare' has the same three filePath modes as 'zenodo prepare':
plain (default, filePath untouched), --hfh-repo-id (rewrite to the
predictable HuggingFace Hub URL, no download), and --self-contained (now
identical to 'zenodo prepare' --self-contained — downloads images, bundles
them inside a single camtrapdp.zip with media.csv's filePath relative to
images/, and removes the loose files — B2SHARE's API caps each record at
100 files, so uploading one file per image the old way isn't viable)."""
import csv
import io
import hashlib
import json
import os
import subprocess
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import yaml
from PIL import Image
from typer.testing import CliRunner

from wildintel_publisher.entrypoints.cli.app import app
from wildintel_publisher.modules.products.infrastructure.common import _image_bucket

runner = CliRunner()

_M1_BUCKET = _image_bucket("m1.jpg")


def _init_software_repo(root: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    (root / "main.py").write_text("print('hello')\n", encoding="utf-8")
    (root / "CITATION.cff").write_text(yaml.safe_dump({
        "cff-version": "1.2.0", "title": "my-app", "version": "1.0.0", "license": "MIT",
        "authors": [{"given-names": "Jane", "family-names": "Doe"}],
        "repository-code": "https://github.com/example/my-app",
    }), encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True)
    subprocess.run(["git", "remote", "add", "origin", "https://github.com/example/my-app.git"], cwd=root, check=True)
    subprocess.run(["git", "add", "-A"], cwd=root, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-q", "-m", "release"], cwd=root, check=True)
    subprocess.run(["git", "tag", "1.0.0"], cwd=root, check=True)
    return root


def _fake_httpx_get_image(self, url, *args, **kwargs):
    response = MagicMock()
    response.raise_for_status.return_value = None
    response.content = b"fake-image-bytes"
    return response


def _media_filepaths(output_dir):
    with (output_dir / "media.csv").open(newline="", encoding="utf-8") as f:
        return [row["filePath"] for row in csv.DictReader(f)]


# ── prepare — the three filePath modes ───────────────────────────────────────

def test_b2share_prepare_plain_mode_leaves_filepath_untouched(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=True)
    output_dir = tmp_path / "b2share_out"

    result = runner.invoke(app, [
        "b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
        "--no-self-contained",
    ])

    assert result.exit_code == 0, result.output
    assert not (output_dir / "images").exists()
    assert not (output_dir / "camtrapdp-local.zip").exists()
    assert _media_filepaths(output_dir) == ["https://trapper.example/m1.jpg?rt=tok1"]
    readme = (output_dir / "README.md").read_text(encoding="utf-8")
    assert "metadata-only" in readme


def test_b2share_prepare_defaults_to_self_contained_for_camtrapdp(camtrapdp_dir, tmp_path):
    # No --self-contained/--no-self-contained/--hfh-repo-id given at all —
    # Camtrap DP now defaults to mirror (self-contained), unlike Plain
    # above, which needs --no-self-contained to opt back into the old
    # behavior.
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "b2share_out"

    with patch("httpx.Client.get", _fake_httpx_get_image):
        result = runner.invoke(app, ["b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir)])

    assert result.exit_code == 0, result.output
    assert (output_dir / "camtrapdp.zip").is_file()
    assert not (output_dir / "media.csv").exists()  # bundled into the zip, loose copy cleaned up


def test_b2share_prepare_excludes_extra_files_from_hfh_output_dir(camtrapdp_dir, tmp_path):
    """input_dir doesn't have to be Trapper's raw output — if it's HFH's own
    processed export instead, it carries extra files (its own
    README/CITATION/LICENSE, images/, camtrapdp-local.zip) that must NOT be
    copied into B2SHARE's own record (only the whitelisted core files)."""
    input_dir = camtrapdp_dir("hfh_out", include_private_media=False)
    (input_dir / "README.md").write_text("# HFH's own README", encoding="utf-8")
    (input_dir / "camtrapdp-local.zip").write_bytes(b"hfh-local-zip")
    (input_dir / "images").mkdir()
    (input_dir / "images" / "m1.jpg").write_bytes(b"hfh-image")
    output_dir = tmp_path / "b2share_out"

    result = runner.invoke(app, [
        "b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
        "--no-self-contained",
    ])

    assert result.exit_code == 0, result.output
    assert (output_dir / "README.md").read_text(encoding="utf-8") != "# HFH's own README"  # B2SHARE generated its own
    assert not (output_dir / "camtrapdp-local.zip").exists()
    assert not (output_dir / "images").exists()


def test_b2share_prepare_hfh_repo_id_mode_rewrites_to_predictable_hfh_url(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "b2share_out"

    result = runner.invoke(app, [
        "b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
        "--hfh-repo-id", "someuser/somedataset",
    ])

    assert result.exit_code == 0, result.output
    assert not (output_dir / "images").exists()
    assert _media_filepaths(output_dir) == [
        f"https://huggingface.co/datasets/someuser/somedataset/resolve/main/images/{_M1_BUCKET}/m1.jpg"
    ]
    readme = (output_dir / "README.md").read_text(encoding="utf-8")
    assert "metadata-only" in readme
    assert "someuser/somedataset" in readme

    # Link mode also gets a camtrapdp-remote.zip (same shape as HFH's own —
    # see common.write_remote_zip): no images embedded (media.csv already
    # points at real HFH URLs), single root folder, ready as GBIF's own
    # --archive-url without needing Hugging Face Hub published in this run.
    zip_path = output_dir / "camtrapdp-remote.zip"
    assert zip_path.is_file()
    with zipfile.ZipFile(zip_path) as zf:
        with zf.open("camtrapdp-remote/media.csv") as mf:
            rows = list(csv.DictReader(line.decode() for line in mf))
    assert rows[0]["filePath"] == (
        f"https://huggingface.co/datasets/someuser/somedataset/resolve/main/images/{_M1_BUCKET}/m1.jpg"
    )
    assert (output_dir / "media.csv").is_file()


def test_b2share_prepare_self_contained_downloads_and_bundles_zip(camtrapdp_dir, tmp_path):
    """--self-contained now behaves exactly like 'zenodo prepare'
    --self-contained: downloads images, bundles them (plus datapackage.json/
    CSVs) inside a single camtrapdp.zip with media.csv's filePath relative
    to images/, and removes the loose sources — B2SHARE's API caps each
    record at 100 files, so keeping (and later uploading) hundreds of loose
    image files isn't viable."""
    input_dir = camtrapdp_dir("trapper_out", include_private_media=True)
    output_dir = tmp_path / "b2share_out"

    with patch("httpx.Client.get", _fake_httpx_get_image):
        result = runner.invoke(app, [
            "b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir), "--self-contained",
        ])

    assert result.exit_code == 0, result.output
    zip_path = output_dir / "camtrapdp.zip"
    assert zip_path.is_file()
    # nested under a single root folder (the zip's own stem) so this same
    # archive also works as GBIF's --archive-url — see write_local_zip.
    with zipfile.ZipFile(zip_path) as zf:
        names = zf.namelist()
        assert f"camtrapdp/images/{_M1_BUCKET}/m1.jpg" in names
        assert zf.read(f"camtrapdp/images/{_M1_BUCKET}/m1.jpg") == b"fake-image-bytes"
        with zf.open("camtrapdp/media.csv") as mf:
            rows = list(csv.DictReader(line.decode() for line in mf))
    assert rows[0]["filePath"] == f"images/{_M1_BUCKET}/m1.jpg"  # 2nd (private) row filtered out beforehand

    # the loose datapackage.json/CSVs/images/ are removed once bundled into the zip
    assert sorted(p.name for p in output_dir.iterdir()) == [
        "CITATION.cff", "LICENSE", "README.md", "camtrapdp.zip", "checksums-sha256.txt", "metadata.json",
    ]
    readme = (output_dir / "README.md").read_text(encoding="utf-8")
    assert "B2SHARE" in readme
    assert "metadata-only" not in readme
    assert "camtrapdp.zip" in readme


def _fake_httpx_get_real_jpeg(width: int, height: int):
    # Random noise compresses poorly (unlike a solid color), so file size
    # scales predictably with resolution — needed to force "over budget"
    # deterministically, and Image.open (used by fit_images_to_size) needs
    # a real JPEG, unlike the plain b"fake-image-bytes" used elsewhere.
    def _fake_get(self, url, *args, **kwargs):
        buffer = io.BytesIO()
        Image.frombytes("RGB", (width, height), os.urandom(width * height * 3)).save(buffer, format="JPEG", quality=95)
        response = MagicMock()
        response.raise_for_status.return_value = None
        response.content = buffer.getvalue()
        return response

    return _fake_get


def test_b2share_prepare_self_contained_resizes_images_to_fit_max_zip_file(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "b2share_out"

    with patch("httpx.Client.get", _fake_httpx_get_real_jpeg(800, 600)):
        result = runner.invoke(app, [
            "b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
            "--self-contained", "--max-zip-file", "0.0001", "--min-image-edge", "50",
        ])

    assert result.exit_code == 0, result.output
    zip_path = output_dir / "camtrapdp.zip"
    assert zip_path.stat().st_size <= round(0.0001 * 1024 ** 3)
    with zipfile.ZipFile(zip_path) as zf:
        with zf.open(f"camtrapdp/images/{_M1_BUCKET}/m1.jpg") as f:
            with Image.open(io.BytesIO(f.read())) as img:
                assert max(img.size) < 800  # smaller than the original 800x600


def test_b2share_prepare_self_contained_fails_when_still_over_max_zip_file(camtrapdp_dir, tmp_path, caplog):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "b2share_out"

    with patch("httpx.Client.get", _fake_httpx_get_real_jpeg(800, 600)):
        result = runner.invoke(app, [
            "b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
            "--self-contained", "--max-zip-file", "0.0001", "--min-image-edge", "700",
        ])

    assert result.exit_code == 1
    assert "over B2SHARE's own" in caplog.text
    assert "GiB per-file upload limit" in caplog.text


def test_b2share_prepare_self_contained_takes_precedence_over_hfh_repo_id(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "b2share_out"

    with patch("httpx.Client.get", _fake_httpx_get_image):
        result = runner.invoke(app, [
            "b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
            "--self-contained", "--hfh-repo-id", "someuser/somedataset",
        ])

    assert result.exit_code == 0, result.output
    assert "Both --self-contained and --hfh-repo-id were given" in result.output
    assert (output_dir / "camtrapdp.zip").is_file()
    assert not (output_dir / "media.csv").exists()  # cleaned up, not rewritten to HFH either
    with zipfile.ZipFile(output_dir / "camtrapdp.zip") as zf:
        with zf.open("camtrapdp/media.csv") as mf:
            rows = list(csv.DictReader(line.decode() for line in mf))
    assert rows[0]["filePath"] == f"images/{_M1_BUCKET}/m1.jpg"  # embedded + relative, not the HFH URL


def test_b2share_prepare_fails_when_input_dir_missing(tmp_path):
    result = runner.invoke(app, ["b2share", "prepare", "--input-dir", str(tmp_path / "missing"), "--output-dir", str(tmp_path / "out")])
    assert result.exit_code == 1


def test_b2share_prepare_refuses_non_empty_output_dir_without_overwrite(camtrapdp_dir, tmp_path, caplog):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "b2share_out"
    output_dir.mkdir()
    (output_dir / "leftover.txt").write_text("x", encoding="utf-8")

    result = runner.invoke(app, ["b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir)])

    assert result.exit_code == 1
    # reported via logging.error, not visible in CliRunner's result.output — check caplog instead.
    assert "already exists and is not empty" in caplog.text
    assert (output_dir / "leftover.txt").is_file()


def test_b2share_prepare_reuses_non_empty_output_dir_with_overwrite(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "b2share_out"
    output_dir.mkdir()
    (output_dir / "leftover.txt").write_text("x", encoding="utf-8")

    result = runner.invoke(app, [
        "b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
        "--overwrite", "--no-self-contained",
    ])

    assert result.exit_code == 0, result.output
    assert (output_dir / "README.md").is_file()


# ── upload / release / sync-pid — mocked B2SHARE REST API ───────────────────

def _fake_response(status_code=200, json_data=None):
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = json_data if json_data is not None else {}
    return response


def _prepared_b2share_export(camtrapdp_dir, tmp_path, *, self_contained=False):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "b2share_out"
    args = ["b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir)]
    if self_contained:
        args.append("--self-contained")
        with patch("httpx.Client.get", _fake_httpx_get_image):
            result = runner.invoke(app, args)
    else:
        args.append("--no-self-contained")
        result = runner.invoke(app, args)
    assert result.exit_code == 0, result.output
    return output_dir


def test_b2share_upload_then_release_then_sync_pid_with_epic_pid(camtrapdp_dir, tmp_path, monkeypatch):
    """Mocks the current InvenioRDM-based B2SHARE API (see b2share.py's own
    module docstring on the platform migration) — create draft, request
    community review, upload each file (init/content/commit), submit for
    review, then read back the PID once a moderator would have accepted it
    (here: as soon as submit-review is called, to keep the test simple)."""
    monkeypatch.setenv("B2SHARE_TOKEN", "faketoken")
    output_dir = _prepared_b2share_export(camtrapdp_dir, tmp_path, self_contained=False)

    state = {"reviewed": False}
    draft_record = {"id": "rec-1", "links": {}, "pids": {}}
    reviewed_record = {
        "id": "rec-1",
        "links": {"self_html": "https://trng-b2share.eudat.eu/records/rec-1"},
        "pids": {"epic": {"identifier": "http://hdl.handle.net/11304/deadbeef-1234", "provider": "epic"}},
    }

    def fake_post(url, **kwargs):
        if url.endswith("/records"):
            return _fake_response(201, draft_record)
        if url.endswith("/draft/pids/doi"):
            # this record only ever gets an ePIC PID at release time (via
            # the community), never a DOI — reserving one ahead of upload
            # isn't available here, and upload_to_b2share must treat that
            # as non-fatal and continue without one.
            return _fake_response(400, {"message": "DOI reservation not available"})
        if url.endswith("/draft/files"):
            return _fake_response(201, {})
        if url.endswith("/commit"):
            return _fake_response(200, {})
        if url.endswith("/draft/actions/submit-review"):
            state["reviewed"] = True
            return _fake_response(200, {})
        raise AssertionError(f"unexpected POST {url}")

    def fake_put(url, **kwargs):
        return _fake_response(200, {})  # both .../draft/review and .../content

    def fake_get(url, **kwargs):
        return _fake_response(200, reviewed_record if state["reviewed"] else draft_record)

    with patch("httpx.post", side_effect=fake_post), patch("httpx.put", side_effect=fake_put), \
         patch("httpx.get", side_effect=fake_get):
        upload_result = runner.invoke(app, ["b2share", "upload", "--output-dir", str(output_dir), "--community-id", "uuid-1"])
        assert upload_result.exit_code == 0, upload_result.output

        record = json.loads((output_dir / "b2share_record.json").read_text(encoding="utf-8"))
        assert record["record_id"] == "rec-1"
        assert record["published"] is False

        release_result = runner.invoke(app, ["b2share", "release", "--output-dir", str(output_dir)])
        assert release_result.exit_code == 0, release_result.output

    record = json.loads((output_dir / "b2share_record.json").read_text(encoding="utf-8"))
    assert record["published"] is True
    assert record["pid"] == "http://hdl.handle.net/11304/deadbeef-1234"  # already a full URL, per the real API
    assert record["pid_kind"] == "epic"

    citation = yaml.safe_load((output_dir / "CITATION.cff").read_text(encoding="utf-8"))
    assert citation["identifiers"][0]["value"] == "http://hdl.handle.net/11304/deadbeef-1234"

    hfh_dir = tmp_path / "hfh_out2"
    hfh_dir.mkdir()
    (hfh_dir / "CITATION.cff").write_text(yaml.safe_dump({"cff-version": "1.2.0", "title": "T"}), encoding="utf-8")

    sync_result = runner.invoke(app, ["b2share", "sync-pid", "--b2share-output-dir", str(output_dir), "--hfh-output-dir", str(hfh_dir)])
    assert sync_result.exit_code == 0, sync_result.output

    hfh_citation = yaml.safe_load((hfh_dir / "CITATION.cff").read_text(encoding="utf-8"))
    assert hfh_citation["identifiers"][0]["value"] == "http://hdl.handle.net/11304/deadbeef-1234"


def test_b2share_upload_self_contained_uploads_only_the_zip_and_metadata_files(camtrapdp_dir, tmp_path, monkeypatch):
    """Since --self-contained now bundles every image inside camtrapdp.zip
    (see the 'prepare' tests above), 'b2share upload' never uploads images
    individually — it only ever sees the handful of files output_dir has
    left (the zip, README, CITATION.cff, LICENSE, checksums), regardless of
    how many images the dataset actually has. This is what keeps it under
    B2SHARE's 100-files-per-record cap."""
    monkeypatch.setenv("B2SHARE_TOKEN", "faketoken")
    output_dir = _prepared_b2share_export(camtrapdp_dir, tmp_path, self_contained=True)
    expected_filenames = {p.name for p in output_dir.iterdir()}
    assert "camtrapdp.zip" in expected_filenames

    draft_record = {"id": "rec-2", "links": {}, "pids": {}}

    def fake_post(url, **kwargs):
        if url.endswith("/records"):
            return _fake_response(201, draft_record)
        if url.endswith("/draft/pids/doi"):
            return _fake_response(201, {"pids": {"doi": {"identifier": "10.1234/b2share.rec2", "provider": "datacite"}}})
        if url.endswith("/draft/files") or url.endswith("/commit"):
            return _fake_response(201, {})
        raise AssertionError(f"unexpected POST {url}")

    uploaded_filenames = []

    def fake_put(url, **kwargs):
        if "/draft/files/" in url and url.endswith("/content"):
            key = url.split("/draft/files/", 1)[1].rsplit("/content", 1)[0]
            uploaded_filenames.append(key)
        return _fake_response(200, {})

    with patch("httpx.post", side_effect=fake_post), patch("httpx.put", side_effect=fake_put):
        result = runner.invoke(app, ["b2share", "upload", "--output-dir", str(output_dir), "--community-id", "uuid-1"])

    assert result.exit_code == 0, result.output
    # metadata.json stays local (internal pipeline bookkeeping) — never uploaded.
    assert set(uploaded_filenames) == expected_filenames - {"metadata.json"}
    assert "m1.jpg" not in uploaded_filenames
    assert "metadata.json" not in uploaded_filenames

    # the DOI, reserved before any file was uploaded, is already baked into
    # the CITATION.cff/README.md that actually got uploaded above.
    citation = yaml.safe_load((output_dir / "CITATION.cff").read_text(encoding="utf-8"))
    assert citation["doi"] == "10.1234/b2share.rec2"
    readme = (output_dir / "README.md").read_text(encoding="utf-8")
    assert "https://doi.org/10.1234/b2share.rec2" in readme
    assert "DOI assigned by B2SHARE upon publication" not in readme

    record = json.loads((output_dir / "b2share_record.json").read_text(encoding="utf-8"))
    assert record["pid"] == "10.1234/b2share.rec2"
    assert record["pid_kind"] == "doi"


def test_b2share_upload_resumes_by_skipping_files_the_draft_already_has(camtrapdp_dir, tmp_path, monkeypatch):
    """Resuming an interrupted upload (see services.publish_orchestrator's
    session persistence — the draft, and this same b2share_record.json,
    survive a crash) must not re-upload whatever the draft already lists
    remotely — InvenioRDM's own files.entries is the source of truth, not
    any local state."""
    monkeypatch.setenv("B2SHARE_TOKEN", "faketoken")
    output_dir = _prepared_b2share_export(camtrapdp_dir, tmp_path, self_contained=False)
    (output_dir / "b2share_record.json").write_text(json.dumps({
        "record_id": "rec-3", "environment": "sandbox", "pid": None, "pid_kind": None,
        "record_url": "https://trng-b2share.eudat.eu/records/rec-3", "published": False,
    }), encoding="utf-8")

    existing_draft = {
        "id": "rec-3", "links": {}, "pids": {},
        "files": {"enabled": True, "count": 1, "entries": {"README.md": {
            "key": "README.md", "checksum": "md5:" + hashlib.md5((output_dir / "README.md").read_bytes()).hexdigest()}}},
    }
    uploaded_filenames = []

    def fake_get(url, **kwargs):
        return _fake_response(200, existing_draft)

    def fake_post(url, **kwargs):
        if url.endswith("/draft/pids/doi"):
            return _fake_response(400, {"message": "DOI reservation not available"})
        if url.endswith("/draft/files") or url.endswith("/commit"):
            return _fake_response(201, {})
        raise AssertionError(f"unexpected POST {url}")

    def fake_put(url, **kwargs):
        if "/draft/files/" in url and url.endswith("/content"):
            key = url.split("/draft/files/", 1)[1].rsplit("/content", 1)[0]
            uploaded_filenames.append(key)
        return _fake_response(200, {})

    with patch("httpx.get", side_effect=fake_get), patch("httpx.post", side_effect=fake_post), \
         patch("httpx.put", side_effect=fake_put):
        result = runner.invoke(app, ["b2share", "upload", "--output-dir", str(output_dir), "--community-id", "uuid-1"])

    assert result.exit_code == 0, result.output
    assert "README.md" not in uploaded_filenames
    assert "CITATION.cff" in uploaded_filenames


def test_b2share_upload_with_existing_record_id_creates_a_linked_new_version(camtrapdp_dir, tmp_path, monkeypatch):
    """--existing-record-id (only consulted when there's no
    b2share_record.json yet) creates a proper InvenioRDM NEW VERSION via
    POST .../versions — a draft linked to the given (already-published)
    record, not an unrelated fresh one. Its own metadata (inherited as a
    copy of the previous version's, per InvenioRDM's own docs) must be
    refreshed with this run's own before files are uploaded."""
    monkeypatch.setenv("B2SHARE_TOKEN", "faketoken")
    output_dir = _prepared_b2share_export(camtrapdp_dir, tmp_path, self_contained=False)

    new_draft = {"id": "rec-new", "links": {}, "pids": {}}
    metadata_put_bodies = []
    uploaded_filenames = []

    def fake_post(url, **kwargs):
        if url.endswith("/records/rec-old/versions"):
            return _fake_response(201, new_draft)
        if url.endswith("/draft/pids/doi"):
            return _fake_response(400, {"message": "DOI reservation not available"})
        if url.endswith("/draft/files") or url.endswith("/commit"):
            return _fake_response(201, {})
        raise AssertionError(f"unexpected POST {url}")

    def fake_put(url, **kwargs):
        if url.endswith("/records/rec-new/draft"):
            metadata_put_bodies.append(kwargs.get("json"))
            return _fake_response(200, new_draft)
        if "/draft/files/" in url and url.endswith("/content"):
            key = url.split("/draft/files/", 1)[1].rsplit("/content", 1)[0]
            uploaded_filenames.append(key)
        return _fake_response(200, {})

    def fake_get(url, **kwargs):
        return _fake_response(200, new_draft)

    with patch("httpx.get", side_effect=fake_get), patch("httpx.post", side_effect=fake_post), \
         patch("httpx.put", side_effect=fake_put):
        result = runner.invoke(app, [
            "b2share", "upload", "--output-dir", str(output_dir), "--community-id", "uuid-1",
            "--existing-record-id", "rec-old",
        ])

    assert result.exit_code == 0, result.output
    assert len(metadata_put_bodies) == 1
    assert metadata_put_bodies[0]["metadata"]["title"]  # this run's own metadata, not empty
    assert "README.md" in uploaded_filenames
    record = json.loads((output_dir / "b2share_record.json").read_text(encoding="utf-8"))
    assert record["record_id"] == "rec-new"


def test_b2share_upload_without_token_reports_error(camtrapdp_dir, tmp_path, monkeypatch):
    monkeypatch.delenv("B2SHARE_TOKEN", raising=False)
    output_dir = _prepared_b2share_export(camtrapdp_dir, tmp_path)

    result = runner.invoke(app, ["b2share", "upload", "--output-dir", str(output_dir), "--community-id", "uuid-1"])

    assert result.exit_code == 1
    assert "No B2SHARE token configured" in result.output


def test_b2share_upload_without_community_id_reports_error(camtrapdp_dir, tmp_path, monkeypatch):
    monkeypatch.setenv("B2SHARE_TOKEN", "faketoken")
    output_dir = _prepared_b2share_export(camtrapdp_dir, tmp_path)

    result = runner.invoke(app, ["b2share", "upload", "--output-dir", str(output_dir)])

    assert result.exit_code == 1
    assert "Missing the EUDAT B2SHARE community UUID" in result.output


def test_b2share_sync_pid_reports_pending_when_no_pid_yet(camtrapdp_dir, tmp_path):
    output_dir = _prepared_b2share_export(camtrapdp_dir, tmp_path)
    (output_dir / "b2share_record.json").write_text(json.dumps({
        "record_id": "rec-1", "environment": "sandbox", "self_contained": False,
        "pid": None, "pid_kind": None, "record_url": "https://x", "published": True,
    }), encoding="utf-8")

    result = runner.invoke(app, ["b2share", "sync-pid", "--b2share-output-dir", str(output_dir), "--hfh-output-dir", str(tmp_path / "hfh_out")])

    assert result.exit_code == 0
    assert "pending approval" in result.output


def test_b2share_search_my_records_lists_published_ones_scoped_to_the_token():
    """Backs the wizard's own 'Search existing records' button (see
    services.b2share_service.search_records) — GET /api/user/records is
    always scoped to the caller's own token, filtered to is_published:true
    via InvenioRDM's own Elasticsearch query-string syntax (no dedicated
    'status' parameter for this endpoint)."""
    from wildintel_publisher.entrypoints import wiring

    def fake_get(url, **kwargs):
        if url.endswith("/records/rec-2/files/CITATION.cff/content"):
            return MagicMock(status_code=200, text="cff-version: 1.2.0\nversion: '4.0'\n")
        assert url.endswith("/user/records")
        assert kwargs["params"]["q"] == "is_published:true AND (camera trap)"
        return _fake_response(200, {"hits": {"hits": [
            {"id": "rec-1", "metadata": {"title": "Camera Trap Survey v1", "version": "1.0"}, "created": "2026-08-01T10:00:00+00:00"},
            {"id": "rec-2", "metadata": {}},
            # an older version of rec-1's dataset — only the latest is listed
            {"id": "rec-0", "metadata": {"title": "Camera Trap Survey v0"}, "versions": {"is_latest": False}},
        ]}})

    with patch("httpx.get", side_effect=fake_get):
        results = wiring.build_b2share().search_records("sandbox", "faketoken", query="camera trap")

    assert results == [
        {"id": "rec-1", "title": "Camera Trap Survey v1", "version": "1.0", "published": "2026-08-01"},  # from "created"
        {"id": "rec-2", "title": "(untitled)", "version": "4.0", "published": None},
    ]


# ── software application: reference-only ("link") mode ──────────────────────

def test_b2share_prepare_software_reference_mode_copies_no_source_and_cites_the_repo(tmp_path):
    """Software has no HFH target — "link" mode (self_contained=False, no
    --hfh-repo-id) must cite the repository itself, not a Hugging Face Hub
    placeholder, and must not copy any source files (see
    SoftwareAdapter.prepare's own mirror=False branch)."""
    input_dir = _init_software_repo(tmp_path / "repo")
    generate = runner.invoke(app, [
        "product", "generate-metadata", "--input-dir", str(input_dir), "--product-type", "software",
    ])
    assert generate.exit_code == 0, generate.output

    output_dir = tmp_path / "b2share_out"
    result = runner.invoke(app, [
        "b2share", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir), "--hfh-repo-id", "",
    ])

    assert result.exit_code == 0, result.output
    assert not (output_dir / "main.py").exists()
    readme = (output_dir / "README.md").read_text(encoding="utf-8")
    assert "https://github.com/example/my-app" in readme
    assert "REPLACE_WITH_HF_USER/dataset" not in readme


def test_b2share_search_my_records_walks_every_page(monkeypatch):
    from wildintel_publisher.entrypoints import wiring

    monkeypatch.setattr("wildintel_publisher.modules.repositories.b2share.infrastructure.b2share_api.SEARCH_PAGE_SIZE", 2)
    pages = {
        1: [{"id": "a", "metadata": {"version": "1"}}, {"id": "b", "metadata": {"version": "1"}}],
        2: [{"id": "c", "metadata": {"version": "1"}}, {"id": "d", "metadata": {"version": "1"}}],
    }
    requested = []

    def fake_get(url, **kwargs):
        requested.append(kwargs["params"]["page"])
        return _fake_response(200, {"hits": {"total": 4, "hits": pages[kwargs["params"]["page"]]}})

    with patch("httpx.get", side_effect=fake_get):
        results = wiring.build_b2share().search_records("sandbox", "faketoken")

    assert [r["id"] for r in results] == ["a", "b", "c", "d"]
    assert requested == [1, 2]  # stops once "total" is reached, with no extra empty page


def test_b2share_release_uses_the_token_of_the_records_own_environment(tmp_path):
    """A record uploaded to production must be released with the production token even while the settings'
    B2SHARE.environment is still 'sandbox' — otherwise the sandbox token goes to b2share.eudat.eu."""
    (tmp_path / "b2share_record.json").write_text(json.dumps({
        "record_id": "abcde-12345", "environment": "production", "pid": None, "record_url": "u", "published": False,
    }), encoding="utf-8")

    with (
        patch("wildintel_publisher.entrypoints.cli.b2share._require_token", return_value="prodtok") as mock_token,
        patch("wildintel_publisher.modules.repositories.b2share.application.use_cases.B2ShareUseCases.release") as mock_release,
    ):
        result = runner.invoke(app, ["b2share", "release", "--output-dir", str(tmp_path)])

    assert result.exit_code == 0, result.output
    mock_token.assert_called_once_with("production")
    mock_release.assert_called_once_with(tmp_path, token="prodtok")


def test_b2share_a_record_waiting_for_a_moderator_is_not_synced(tmp_path, monkeypatch):
    """The published view of a record does not exist until a moderator accepts it: its DOI does not resolve yet."""
    monkeypatch.setenv("B2SHARE_TOKEN", "faketoken")
    (tmp_path / "b2share_record.json").write_text(json.dumps({
        "record_id": "rec-1", "environment": "sandbox", "pid": "10.1/x", "pid_kind": "doi", "record_url": "u", "published": False,
    }), encoding="utf-8")
    (tmp_path / "CITATION.cff").write_text("cff-version: 1.2.0\ntitle: T\nmessage: m\nauthors: [{name: A}]\n", encoding="utf-8")
    draft = {"id": "rec-1", "links": {}, "pids": {"doi": {"identifier": "10.1/x"}}}

    def fake_get(url, **kwargs):
        return _fake_response(200, draft) if url.endswith("/draft") else _fake_response(404, {"message": "not found"})

    with patch("httpx.post", return_value=_fake_response(200, {})), patch("httpx.get", side_effect=fake_get):
        released = runner.invoke(app, ["b2share", "release", "--output-dir", str(tmp_path)])
    assert released.exit_code == 0, released.output
    assert "waiting for a moderator" in " ".join(released.output.split())

    record = json.loads((tmp_path / "b2share_record.json").read_text(encoding="utf-8"))
    assert (record["published"], record["accepted"]) == (True, False)

    hfh_dir = tmp_path / "hfh"
    hfh_dir.mkdir()
    (hfh_dir / "CITATION.cff").write_text("cff-version: 1.2.0\ntitle: T\nmessage: m\nauthors: [{name: A}]\n", encoding="utf-8")
    synced = runner.invoke(app, ["b2share", "sync-pid", "--b2share-output-dir", str(tmp_path), "--hfh-output-dir", str(hfh_dir)])
    assert "nothing was written" in " ".join(synced.output.split()), synced.output
    assert "10.1/x" not in (hfh_dir / "CITATION.cff").read_text(encoding="utf-8")
