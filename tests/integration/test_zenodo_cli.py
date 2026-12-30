"""Integration tests for 'zenodo prepare/upload/release/sync-doi' — the
Zenodo REST API and image downloads are mocked out (no real network)."""
import csv
import io
import hashlib
import json
import os
import subprocess
import zipfile
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml
from PIL import Image
from typer.testing import CliRunner

from wildintel_publisher.entrypoints.cli.app import app
from wildintel_publisher.modules.products.infrastructure.common import _image_bucket

runner = CliRunner()


@pytest.fixture(autouse=True)
def _no_real_default_preview_call(request):
    """upload_to_zenodo's last step (set_default_preview) talks to Zenodo's
    InvenioRDM API, which most upload tests below don't fake — neutralized
    here, except for the tests exercising it directly."""
    if "real_default_preview" in request.keywords:
        yield None
        return
    with patch("wildintel_publisher.modules.repositories.zenodo.infrastructure.zenodo_api.set_default_preview") as mock_set:
        yield mock_set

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

def test_zenodo_prepare_plain_mode_leaves_filepath_untouched(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=True)
    output_dir = tmp_path / "zenodo_out"

    result = runner.invoke(app, [
        "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
        "--no-self-contained",
    ])

    assert result.exit_code == 0, result.output
    assert not (output_dir / "images").exists()
    assert not (output_dir / "camtrapdp.zip").exists()
    assert _media_filepaths(output_dir) == ["https://trapper.example/m1.jpg?rt=tok1"]


def test_zenodo_prepare_defaults_to_self_contained_for_camtrapdp(camtrapdp_dir, tmp_path):
    # No --self-contained/--no-self-contained/--hfh-repo-id given at all —
    # Camtrap DP now defaults to mirror (self-contained), unlike Plain
    # above, which needs --no-self-contained to opt back into the old
    # behavior.
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "zenodo_out"

    with patch("httpx.Client.get", _fake_httpx_get_image):
        result = runner.invoke(app, ["zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir)])

    assert result.exit_code == 0, result.output
    assert (output_dir / "camtrapdp.zip").is_file()
    assert not (output_dir / "media.csv").exists()  # bundled into the zip, loose copy cleaned up


def test_zenodo_prepare_excludes_stale_raw_camtrapdp_zip(camtrapdp_dir, tmp_path):
    """Regression test: input_dir may carry Trapper's original camtrapdp.zip
    (kept alongside the extracted files) — it must NOT be copied verbatim,
    since it's stale as soon as private media gets filtered out below."""
    input_dir = camtrapdp_dir("trapper_out", include_private_media=True)
    (input_dir / "camtrapdp.zip").write_bytes(b"stale-zip-with-private-media-still-inside")
    output_dir = tmp_path / "zenodo_out"

    result = runner.invoke(app, [
        "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
        "--no-self-contained",
    ])

    assert result.exit_code == 0, result.output
    assert not (output_dir / "camtrapdp.zip").exists()


def test_zenodo_prepare_hfh_repo_id_mode_rewrites_to_predictable_hfh_url(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "zenodo_out"

    result = runner.invoke(app, [
        "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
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
        names = zf.namelist()
        assert names == [
            "camtrapdp-remote/datapackage.json", "camtrapdp-remote/deployments.csv",
            "camtrapdp-remote/media.csv", "camtrapdp-remote/observations.csv",
        ]
        with zf.open("camtrapdp-remote/media.csv") as mf:
            rows = list(csv.DictReader(line.decode() for line in mf))
    assert rows[0]["filePath"] == (
        f"https://huggingface.co/datasets/someuser/somedataset/resolve/main/images/{_M1_BUCKET}/m1.jpg"
    )
    # the loose tables (with the same rewritten URL) still stay alongside it too
    assert (output_dir / "media.csv").is_file()


def test_zenodo_prepare_self_contained_mode_downloads_images_and_bundles_zip(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "zenodo_out"

    with patch("httpx.Client.get", _fake_httpx_get_image):
        result = runner.invoke(app, [
            "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir), "--self-contained",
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
    assert rows[0]["filePath"] == f"images/{_M1_BUCKET}/m1.jpg"

    # the loose datapackage.json/CSVs/images/ are removed once bundled into the zip —
    # output_dir ends up with just camtrapdp.zip, README.md, CITATION.cff, LICENSE,
    # checksums and metadata.json (the generated wrapper files, kept as-is).
    assert sorted(p.name for p in output_dir.iterdir()) == [
        "CITATION.cff", "LICENSE", "README.md", "camtrapdp.zip", "checksums-sha256.txt", "metadata.json",
    ]

    readme = (output_dir / "README.md").read_text(encoding="utf-8")
    assert "self-contained" in readme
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


def test_zenodo_prepare_self_contained_resizes_images_to_fit_max_zip_file(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "zenodo_out"

    with patch("httpx.Client.get", _fake_httpx_get_real_jpeg(800, 600)):
        result = runner.invoke(app, [
            "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
            "--self-contained", "--max-zip-file", "0.0001", "--min-image-edge", "50",
        ])

    assert result.exit_code == 0, result.output
    zip_path = output_dir / "camtrapdp.zip"
    assert zip_path.stat().st_size <= round(0.0001 * 1024 ** 3)
    with zipfile.ZipFile(zip_path) as zf:
        with zf.open(f"camtrapdp/images/{_M1_BUCKET}/m1.jpg") as f:
            with Image.open(io.BytesIO(f.read())) as img:
                assert max(img.size) < 800  # smaller than the original 800x600


def test_zenodo_prepare_self_contained_fails_when_still_over_max_zip_file(camtrapdp_dir, tmp_path, caplog):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "zenodo_out"

    with patch("httpx.Client.get", _fake_httpx_get_real_jpeg(800, 600)):
        result = runner.invoke(app, [
            "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
            "--self-contained", "--max-zip-file", "0.0001", "--min-image-edge", "700",
        ])

    assert result.exit_code == 1
    assert "over Zenodo's own" in caplog.text
    assert "GiB per-file upload limit" in caplog.text


def test_zenodo_prepare_self_contained_takes_precedence_over_hfh_repo_id(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "zenodo_out"

    with patch("httpx.Client.get", _fake_httpx_get_image):
        result = runner.invoke(app, [
            "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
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


def test_zenodo_prepare_fails_when_input_dir_missing(tmp_path):
    result = runner.invoke(app, ["zenodo", "prepare", "--input-dir", str(tmp_path / "missing"), "--output-dir", str(tmp_path / "out")])
    assert result.exit_code == 1


def test_zenodo_prepare_refuses_non_empty_output_dir_without_overwrite(camtrapdp_dir, tmp_path, caplog):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "zenodo_out"
    output_dir.mkdir()
    (output_dir / "leftover.txt").write_text("x", encoding="utf-8")

    result = runner.invoke(app, ["zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir)])

    assert result.exit_code == 1
    # reported via logging.error, not visible in CliRunner's result.output — check caplog instead.
    assert "already exists and is not empty" in caplog.text
    assert (output_dir / "leftover.txt").is_file()


def test_zenodo_prepare_reuses_non_empty_output_dir_with_overwrite(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "zenodo_out"
    output_dir.mkdir()
    (output_dir / "leftover.txt").write_text("x", encoding="utf-8")

    result = runner.invoke(app, [
        "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
        "--overwrite", "--no-self-contained",
    ])

    assert result.exit_code == 0, result.output
    assert (output_dir / "README.md").is_file()


# ── upload / release / sync-doi — mocked Zenodo REST API ────────────────────

def _fake_response(status_code=200, json_data=None):
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = json_data if json_data is not None else {}
    return response


def _prepared_zenodo_export(camtrapdp_dir, tmp_path):
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "zenodo_out"
    result = runner.invoke(app, [
        "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir),
        "--no-self-contained",
    ])
    assert result.exit_code == 0, result.output
    return output_dir


def test_zenodo_upload_never_uploads_metadata_json(camtrapdp_dir, tmp_path, monkeypatch):
    """metadata.json is internal pipeline bookkeeping (product_type,
    publish_history...) — kept in output_dir for chaining/re-reading, but
    must never reach Zenodo itself."""
    monkeypatch.setenv("ZENODO_TOKEN", "faketoken")
    output_dir = _prepared_zenodo_export(camtrapdp_dir, tmp_path)
    assert (output_dir / "metadata.json").is_file()

    draft_deposition = {"id": 555, "links": {"bucket": "https://sandbox.zenodo.org/api/files/bucket-abc"}, "metadata": {"prereserve_doi": {"doi": "10.5281/zenodo.555"}}}
    uploaded_filenames = []

    def fake_post(url, **kwargs):
        if url.endswith("/deposit/depositions"):
            return _fake_response(201, draft_deposition)
        raise AssertionError(f"unexpected POST {url}")

    def fake_put(url, **kwargs):
        if url.endswith("/deposit/depositions/555"):
            return _fake_response(200, draft_deposition)
        uploaded_filenames.append(url.rsplit("/", 1)[-1])
        return _fake_response(201, {})  # file upload to bucket

    with patch("httpx.post", side_effect=fake_post), patch("httpx.put", side_effect=fake_put):
        result = runner.invoke(app, ["zenodo", "upload", "--output-dir", str(output_dir)])

    assert result.exit_code == 0, result.output
    assert "metadata.json" not in uploaded_filenames
    assert "README.md" in uploaded_filenames


def test_zenodo_upload_sets_readme_as_the_default_preview(camtrapdp_dir, tmp_path, monkeypatch, _no_real_default_preview_call):
    """Otherwise Zenodo previews checksums-sha256.txt, the first previewable
    file alphabetically."""
    monkeypatch.setenv("ZENODO_TOKEN", "faketoken")
    output_dir = _prepared_zenodo_export(camtrapdp_dir, tmp_path)
    draft_deposition = {"id": 555, "links": {"bucket": "https://sandbox.zenodo.org/api/files/bucket-abc"}, "metadata": {}}

    def fake_post(url, **kwargs):
        return _fake_response(201, draft_deposition)

    def fake_put(url, **kwargs):
        return _fake_response(200, draft_deposition)

    with patch("httpx.post", side_effect=fake_post), patch("httpx.put", side_effect=fake_put):
        result = runner.invoke(app, ["zenodo", "upload", "--output-dir", str(output_dir)])

    assert result.exit_code == 0, result.output
    _no_real_default_preview_call.assert_called_once_with(
        "https://sandbox.zenodo.org/api", "faketoken", 555, "README.md", copyright_text=None,
    )


@pytest.mark.real_default_preview
def test_set_default_preview_round_trips_the_draft_through_the_inveniordm_api():
    """A full GET -> PUT of /records/{id}/draft (that PUT replaces the whole
    draft), keeping metadata/access and only setting files.default_preview."""
    from wildintel_publisher.modules.repositories.zenodo.infrastructure.zenodo_api import set_default_preview

    draft = {"metadata": {"title": "T"}, "access": {"record": "public"}, "files": {"enabled": True, "entries": {}}}
    put_calls = []

    def fake_get(url, **kwargs):
        assert url == "https://sandbox.zenodo.org/api/records/555/draft"
        assert kwargs["headers"]["Accept"] == "application/vnd.inveniordm.v1+json"
        return _fake_response(200, draft)

    def fake_put(url, **kwargs):
        put_calls.append((url, kwargs["json"]))
        return _fake_response(200, {})

    with patch("httpx.get", side_effect=fake_get), patch("httpx.put", side_effect=fake_put):
        set_default_preview("https://sandbox.zenodo.org/api", "tok", 555, "README.md")

    assert put_calls == [(
        "https://sandbox.zenodo.org/api/records/555/draft",
        {"metadata": {"title": "T"}, "access": {"record": "public"}, "files": {"enabled": True, "default_preview": "README.md"}},
    )]


@pytest.mark.real_default_preview
def test_set_default_preview_also_sets_the_copyright_through_the_inveniordm_api():
    """The legacy deposit API drops "copyright" silently — it goes in the same
    RDM round-trip as the default preview, merged into the draft's metadata."""
    from wildintel_publisher.modules.repositories.zenodo.infrastructure.zenodo_api import set_default_preview

    draft = {"metadata": {"title": "T"}, "access": {"record": "public"}, "files": {"enabled": True}}
    put_calls = []

    with (
        patch("httpx.get", side_effect=lambda url, **k: _fake_response(200, draft)),
        patch("httpx.put", side_effect=lambda url, **k: put_calls.append(k["json"]) or _fake_response(200, {})),
    ):
        set_default_preview("https://zenodo.org/api", "tok", 7, "README.md", copyright_text="© 2026 University of Huelva")
        set_default_preview("https://zenodo.org/api", "tok", 7, None, copyright_text="© 2026 University of Huelva")

    assert put_calls[0]["metadata"] == {"title": "T", "copyright": "© 2026 University of Huelva"}
    assert put_calls[0]["files"] == {"enabled": True, "default_preview": "README.md"}
    assert put_calls[1]["files"] == {"enabled": True}   # no preview file -> no default_preview key


def test_zenodo_upload_does_not_fail_when_the_default_preview_cannot_be_set(camtrapdp_dir, tmp_path, monkeypatch, _no_real_default_preview_call):
    monkeypatch.setenv("ZENODO_TOKEN", "faketoken")
    output_dir = _prepared_zenodo_export(camtrapdp_dir, tmp_path)
    draft_deposition = {"id": 555, "links": {"bucket": "https://sandbox.zenodo.org/api/files/bucket-abc"}, "metadata": {}}
    _no_real_default_preview_call.side_effect = RuntimeError("boom")

    with (
        patch("httpx.post", side_effect=lambda url, **k: _fake_response(201, draft_deposition)),
        patch("httpx.put", side_effect=lambda url, **k: _fake_response(200, draft_deposition)),
    ):
        result = runner.invoke(app, ["zenodo", "upload", "--output-dir", str(output_dir)])

    assert result.exit_code == 0, result.output
    assert "Could not set the default preview / copyright" in result.output


def test_zenodo_upload_then_release_then_sync_doi(camtrapdp_dir, tmp_path, monkeypatch):
    monkeypatch.setenv("ZENODO_TOKEN", "faketoken")
    output_dir = _prepared_zenodo_export(camtrapdp_dir, tmp_path)

    state = {"published": False}
    draft_deposition = {"id": 555, "links": {"bucket": "https://sandbox.zenodo.org/api/files/bucket-abc"}, "metadata": {"prereserve_doi": {"doi": "10.5281/zenodo.555"}}}
    published_deposition = {
        "id": 555,
        "links": {"bucket": "https://sandbox.zenodo.org/api/files/bucket-abc", "record_html": "https://sandbox.zenodo.org/records/555"},
        "metadata": {"doi": "10.5281/zenodo.555"},
        "doi": "10.5281/zenodo.555",
    }

    def fake_post(url, **kwargs):
        if url.endswith("/deposit/depositions"):
            return _fake_response(201, draft_deposition)
        if url.endswith("/actions/publish"):
            state["published"] = True
            return _fake_response(202, published_deposition)
        raise AssertionError(f"unexpected POST {url}")

    def fake_put(url, **kwargs):
        if url.endswith("/deposit/depositions/555"):
            return _fake_response(200, draft_deposition)
        return _fake_response(201, {})  # file upload to bucket

    def fake_get(url, **kwargs):
        return _fake_response(200, published_deposition if state["published"] else draft_deposition)

    with patch("httpx.post", side_effect=fake_post), patch("httpx.put", side_effect=fake_put), patch("httpx.get", side_effect=fake_get):
        upload_result = runner.invoke(app, ["zenodo", "upload", "--output-dir", str(output_dir)])
        assert upload_result.exit_code == 0, upload_result.output

        record = json.loads((output_dir / "zenodo_record.json").read_text(encoding="utf-8"))
        assert record["deposition_id"] == 555
        assert record["published"] is False

        release_result = runner.invoke(app, ["zenodo", "release", "--output-dir", str(output_dir)])
        assert release_result.exit_code == 0, release_result.output

    record = json.loads((output_dir / "zenodo_record.json").read_text(encoding="utf-8"))
    assert record["published"] is True
    # the sandbox reserves a DOI with the prefix of production but registers it with its own
    assert record["doi"] == "10.5072/zenodo.555"

    citation = yaml.safe_load((output_dir / "CITATION.cff").read_text(encoding="utf-8"))
    assert citation["identifiers"][0]["value"] == "10.5072/zenodo.555"  # sandbox -> identifiers, not top-level doi

    # sync-doi reflects the same DOI into an (unrelated, here reused) hfh export dir
    hfh_dir = tmp_path / "hfh_out"
    hfh_dir.mkdir()
    (hfh_dir / "CITATION.cff").write_text(yaml.safe_dump({"cff-version": "1.2.0", "title": "T"}), encoding="utf-8")

    sync_result = runner.invoke(app, ["zenodo", "sync-doi", "--zenodo-output-dir", str(output_dir), "--hfh-output-dir", str(hfh_dir)])
    assert sync_result.exit_code == 0, sync_result.output

    hfh_citation = yaml.safe_load((hfh_dir / "CITATION.cff").read_text(encoding="utf-8"))
    assert hfh_citation["identifiers"][0]["value"] == "10.5072/zenodo.555"


def test_zenodo_release_uses_the_token_of_the_records_own_environment(tmp_path):
    """A record uploaded to production must be released with the production
    token even while the settings' ZENODO.environment is still 'sandbox' —
    otherwise the sandbox token goes to zenodo.org and gets a 403."""
    (tmp_path / "zenodo_record.json").write_text(json.dumps({
        "deposition_id": 1, "environment": "production", "doi": None, "record_url": "u", "published": False,
    }), encoding="utf-8")

    with (
        patch("wildintel_publisher.entrypoints.cli.zenodo._require_token", return_value="prodtok") as mock_token,
        patch("wildintel_publisher.modules.repositories.zenodo.application.use_cases.ZenodoUseCases.release") as mock_release,
    ):
        result = runner.invoke(app, ["zenodo", "release", "--output-dir", str(tmp_path)])

    assert result.exit_code == 0, result.output
    mock_token.assert_called_once_with("production")
    mock_release.assert_called_once_with(tmp_path, token="prodtok")


def test_zenodo_upload_production_mode_reserves_doi_and_patches_citation_and_readme_before_uploading(camtrapdp_dir, tmp_path, monkeypatch):
    """In production, the DOI Zenodo prereserves in update_deposition_metadata's
    own response is already usable — upload_to_zenodo must patch
    CITATION.cff's top-level doi/url AND README.md's placeholder with it
    BEFORE uploading any file, so what actually lands on Zenodo already has
    the DOI baked in (unlike before this behavior existed, where README.md
    only ever got it via a separate, manual re-upload)."""
    monkeypatch.setenv("ZENODO_TOKEN", "faketoken")
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "zenodo_out"
    # The images of the sample package are at an address that does not exist.
    with patch("wildintel_publisher.modules.products.infrastructure.camtrapdp_adapter.common.download_public_images", return_value={"failures": []}):
        prepare_result = runner.invoke(app, [
            "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir), "--self-contained",
        ])
    assert prepare_result.exit_code == 0, prepare_result.output
    assert "(DOI assigned by Zenodo upon publication)" in (output_dir / "README.md").read_text(encoding="utf-8")

    draft_deposition = {
        "id": 777, "links": {"bucket": "https://zenodo.org/api/files/bucket-xyz"},
        "metadata": {"prereserve_doi": {"doi": "10.5281/zenodo.777"}},
    }

    def fake_post(url, **kwargs):
        if url.endswith("/deposit/depositions"):
            return _fake_response(201, draft_deposition)
        raise AssertionError(f"unexpected POST {url}")

    def fake_put(url, **kwargs):
        if url.endswith("/deposit/depositions/777"):
            return _fake_response(200, draft_deposition)
        return _fake_response(201, {})  # file upload to bucket

    with patch("httpx.post", side_effect=fake_post), patch("httpx.put", side_effect=fake_put):
        result = runner.invoke(app, [
            "zenodo", "upload", "--output-dir", str(output_dir), "--environment", "production",
        ])

    assert result.exit_code == 0, result.output
    citation = yaml.safe_load((output_dir / "CITATION.cff").read_text(encoding="utf-8"))
    assert citation["doi"] == "10.5281/zenodo.777"
    readme = (output_dir / "README.md").read_text(encoding="utf-8")
    assert "https://doi.org/10.5281/zenodo.777" in readme
    assert "(DOI assigned by Zenodo upon publication)" not in readme

    record = json.loads((output_dir / "zenodo_record.json").read_text(encoding="utf-8"))
    assert record["doi"] == "10.5281/zenodo.777"


def test_zenodo_upload_sandbox_mode_writes_the_test_doi_in_the_readme_with_a_note(camtrapdp_dir, tmp_path, monkeypatch):
    """Sandbox DOIs aren't citable — CITATION.cff records it in identifiers, never as the top-level doi/url (see
    _patch_citation_with_doi) — but the README shows it, with a note that it is only for testing."""
    monkeypatch.setenv("ZENODO_TOKEN", "faketoken")
    input_dir = camtrapdp_dir("trapper_out", include_private_media=False)
    output_dir = tmp_path / "zenodo_out"
    # The images of the sample package are at an address that does not exist.
    with patch("wildintel_publisher.modules.products.infrastructure.camtrapdp_adapter.common.download_public_images", return_value={"failures": []}):
        prepare_result = runner.invoke(app, [
            "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir), "--self-contained",
        ])
    assert prepare_result.exit_code == 0, prepare_result.output

    draft_deposition = {
        "id": 888, "links": {"bucket": "https://sandbox.zenodo.org/api/files/bucket-abc"},
        "metadata": {"prereserve_doi": {"doi": "10.5072/zenodo.888"}},
    }

    def fake_post(url, **kwargs):
        if url.endswith("/deposit/depositions"):
            return _fake_response(201, draft_deposition)
        raise AssertionError(f"unexpected POST {url}")

    def fake_put(url, **kwargs):
        if url.endswith("/deposit/depositions/888"):
            return _fake_response(200, draft_deposition)
        return _fake_response(201, {})

    with patch("httpx.post", side_effect=fake_post), patch("httpx.put", side_effect=fake_put):
        result = runner.invoke(app, ["zenodo", "upload", "--output-dir", str(output_dir)])  # default: sandbox

    assert result.exit_code == 0, result.output
    citation = yaml.safe_load((output_dir / "CITATION.cff").read_text(encoding="utf-8"))
    assert "doi" not in citation
    assert citation["identifiers"][0]["value"] == "10.5072/zenodo.888"
    readme = (output_dir / "README.md").read_text(encoding="utf-8")
    assert "(DOI assigned by Zenodo upon publication)" not in readme
    assert "https://doi.org/10.5072/zenodo.888 (Zenodo Sandbox DOI, for testing only)" in readme


def test_zenodo_upload_without_token_reports_error(camtrapdp_dir, tmp_path, monkeypatch):
    monkeypatch.delenv("ZENODO_TOKEN", raising=False)
    output_dir = _prepared_zenodo_export(camtrapdp_dir, tmp_path)

    result = runner.invoke(app, ["zenodo", "upload", "--output-dir", str(output_dir)])

    assert result.exit_code == 1
    assert "No Zenodo token configured" in result.output


def test_zenodo_upload_resumes_by_skipping_files_the_deposition_already_has(camtrapdp_dir, tmp_path, monkeypatch):
    """Resuming an interrupted upload (see services.publish_orchestrator's
    session persistence — the deposition, and this same zenodo_record.json,
    survive a crash) must not re-upload whatever the deposition already
    lists remotely — the remote listing is the source of truth, not any
    local state."""
    monkeypatch.setenv("ZENODO_TOKEN", "faketoken")
    output_dir = _prepared_zenodo_export(camtrapdp_dir, tmp_path)
    (output_dir / "zenodo_record.json").write_text(json.dumps({
        "deposition_id": 555, "environment": "sandbox", "doi": None,
        "record_url": "https://sandbox.zenodo.org/deposit/555", "published": False,
    }), encoding="utf-8")

    existing_deposition = {
        "id": 555, "links": {"bucket": "https://sandbox.zenodo.org/api/files/bucket-abc"},
        "metadata": {}, "state": "unsubmitted", "submitted": False,
        "files": [{"id": "f1", "filename": "README.md", "checksum": hashlib.md5((output_dir / "README.md").read_bytes()).hexdigest()}],
    }
    uploaded_filenames = []

    def fake_get(url, **kwargs):
        return _fake_response(200, existing_deposition)

    def fake_put(url, **kwargs):
        if url.endswith("/deposit/depositions/555"):
            return _fake_response(200, existing_deposition)
        uploaded_filenames.append(url.rsplit("/", 1)[-1])
        return _fake_response(201, {})

    with patch("httpx.get", side_effect=fake_get), patch("httpx.put", side_effect=fake_put):
        result = runner.invoke(app, ["zenodo", "upload", "--output-dir", str(output_dir)])

    assert result.exit_code == 0, result.output
    assert "README.md" not in uploaded_filenames
    assert "CITATION.cff" in uploaded_filenames


def test_zenodo_upload_with_existing_deposition_id_creates_a_linked_new_version(camtrapdp_dir, tmp_path, monkeypatch):
    """--existing-deposition-id (only consulted when there's no
    zenodo_record.json yet) creates a proper Zenodo NEW VERSION via
    actions/newversion — a draft linked to the given (already-published)
    deposition, not an unrelated fresh one. Its own inherited file (a
    snapshot of the previous version's) must be deleted before this run's
    own files are uploaded."""
    monkeypatch.setenv("ZENODO_TOKEN", "faketoken")
    output_dir = _prepared_zenodo_export(camtrapdp_dir, tmp_path)

    new_draft = {
        "id": 1000, "links": {"bucket": "https://sandbox.zenodo.org/api/files/bucket-new"},
        "metadata": {"prereserve_doi": {"doi": "10.5281/zenodo.1000"}},
        "files": [{"id": "inherited-file-1", "filename": "old_version.csv"}],
    }
    deleted_file_urls = []
    uploaded_filenames = []

    def fake_post(url, **kwargs):
        if url.endswith("/deposit/depositions/999/actions/newversion"):
            return _fake_response(201, {"links": {"latest_draft": "https://sandbox.zenodo.org/api/deposit/depositions/1000"}})
        raise AssertionError(f"unexpected POST {url}")

    def fake_get(url, **kwargs):
        if url == "https://sandbox.zenodo.org/api/deposit/depositions/1000":
            return _fake_response(200, new_draft)
        raise AssertionError(f"unexpected GET {url}")

    def fake_put(url, **kwargs):
        if url.endswith("/deposit/depositions/1000"):
            return _fake_response(200, new_draft)
        uploaded_filenames.append(url.rsplit("/", 1)[-1])
        return _fake_response(201, {})

    def fake_delete(url, **kwargs):
        deleted_file_urls.append(url)
        return _fake_response(204, {})

    with (
        patch("httpx.post", side_effect=fake_post), patch("httpx.get", side_effect=fake_get),
        patch("httpx.put", side_effect=fake_put), patch("httpx.delete", side_effect=fake_delete),
    ):
        result = runner.invoke(app, [
            "zenodo", "upload", "--output-dir", str(output_dir), "--existing-deposition-id", "999",
        ])

    assert result.exit_code == 0, result.output
    assert deleted_file_urls == ["https://sandbox.zenodo.org/api/deposit/depositions/1000/files/inherited-file-1"]
    assert "README.md" in uploaded_filenames
    record = json.loads((output_dir / "zenodo_record.json").read_text(encoding="utf-8"))
    assert record["deposition_id"] == 1000


def test_zenodo_sync_doi_fails_when_not_yet_published(camtrapdp_dir, tmp_path):
    output_dir = _prepared_zenodo_export(camtrapdp_dir, tmp_path)
    (output_dir / "zenodo_record.json").write_text(json.dumps({
        "deposition_id": 1, "environment": "sandbox", "doi": None, "record_url": "https://x", "published": False,
    }), encoding="utf-8")

    result = runner.invoke(app, ["zenodo", "sync-doi", "--zenodo-output-dir", str(output_dir), "--hfh-output-dir", str(tmp_path / "hfh_out")])

    assert result.exit_code == 1


def test_zenodo_search_my_depositions_lists_published_ones_scoped_to_the_token():
    """Backs the wizard's own 'Search existing depositions' button (see
    services.zenodo_service.search_depositions) — unlike GBIF's public
    Registry search (by organization), Zenodo's deposit API is always
    scoped to the caller's own token, so there's no separate 'by
    organization' parameter here."""
    from wildintel_publisher.entrypoints import wiring

    def fake_get(url, **kwargs):
        if url.endswith("/records/222/files/CITATION.cff/content"):
            return MagicMock(status_code=200, text="cff-version: 1.2.0\nversion: '2.0'\n")
        if "/files/" in url:
            return MagicMock(status_code=404, text="")
        assert url.endswith("/deposit/depositions")
        assert kwargs["params"]["status"] == "published"
        assert kwargs["params"]["q"] == "camera trap"
        return _fake_response(200, [
            {"id": 111, "metadata": {"title": "Camera Trap Survey v1", "version": "1.0", "publication_date": "2026-09-25"}},
            {"id": 222, "metadata": {}},
            {"id": 333, "metadata": {"title": "No version anywhere"}},
        ])

    with patch("httpx.get", side_effect=fake_get):
        results = wiring.build_zenodo().search_depositions("sandbox", "faketoken", query="camera trap")

    assert results == [
        {"id": "111", "title": "Camera Trap Survey v1", "version": "1.0", "published": "2026-09-25"},  # Zenodo's own metadata
        {"id": "222", "title": "(untitled)", "version": "2.0", "published": None},  # version from its CITATION.cff
        {"id": "333", "title": "No version anywhere", "version": None, "published": None},
    ]


# ── software application: reference-only ("link") mode ──────────────────────

def test_zenodo_prepare_software_reference_mode_copies_no_source_and_cites_the_repo(tmp_path):
    """Software has no HFH target — "link" mode (self_contained=False, no
    --hfh-repo-id) must cite the repository itself, not a Hugging Face Hub
    placeholder, and must not copy any source files (see
    SoftwareAdapter.prepare's own mirror=False branch)."""
    input_dir = _init_software_repo(tmp_path / "repo")
    generate = runner.invoke(app, [
        "product", "generate-metadata", "--input-dir", str(input_dir), "--product-type", "software",
    ])
    assert generate.exit_code == 0, generate.output

    output_dir = tmp_path / "zenodo_out"
    result = runner.invoke(app, [
        "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir), "--hfh-repo-id", "",
    ])

    assert result.exit_code == 0, result.output
    assert not (output_dir / "main.py").exists()
    readme = (output_dir / "README.md").read_text(encoding="utf-8")
    assert "https://github.com/example/my-app" in readme
    assert "REPLACE_WITH_HF_USER/dataset" not in readme


def test_zenodo_prepare_software_self_contained_mode_zips_the_original_repo_files(tmp_path):
    """Self-contained ("Mirror") mode bundles the whole repo into a zip — its
    contents come straight from the clone itself (input_dir), so the repo's
    own README.md/CITATION.cff keep their real names inside the zip, instead
    of a SOURCE_-renamed copy sitting alongside a newly-generated one under
    the same original name (see SoftwareAdapter.bundle_local_zip)."""
    input_dir = _init_software_repo(tmp_path / "repo")
    (input_dir / "README.md").write_text("# my-app\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=input_dir, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", "commit", "-qm", "readme"], cwd=input_dir, check=True)
    subprocess.run(["git", "tag", "-f", "1.0.0"], cwd=input_dir, check=True)
    generate = runner.invoke(app, [
        "product", "generate-metadata", "--input-dir", str(input_dir), "--product-type", "software",
    ])
    assert generate.exit_code == 0, generate.output

    output_dir = tmp_path / "zenodo_out"
    result = runner.invoke(app, [
        "zenodo", "prepare", "--input-dir", str(input_dir), "--output-dir", str(output_dir), "--self-contained",
    ])

    assert result.exit_code == 0, result.output
    # Only the generated citation files + the zip survive loose in output_dir
    # — everything else (the repo's own files) is only inside the zip.
    assert not (output_dir / "main.py").exists()
    assert (output_dir / "README.md").is_file()
    assert (output_dir / "CITATION.cff").is_file()

    with zipfile.ZipFile(output_dir / "software.zip") as zf:
        names = set(zf.namelist())
    assert "main.py" in names
    assert "README.md" in names  # the repo's own, real name — not SOURCE_README.md
    assert "CITATION.cff" in names
    assert not any(name.startswith(".git/") for name in names)
    assert "metadata.json" not in names


def test_zenodo_search_my_depositions_walks_every_page(monkeypatch):
    from wildintel_publisher.entrypoints import wiring

    monkeypatch.setattr("wildintel_publisher.modules.repositories.zenodo.infrastructure.zenodo_api.SEARCH_PAGE_SIZE", 2)
    pages = {1: [{"id": 1, "metadata": {"version": "1"}}, {"id": 2, "metadata": {"version": "1"}}],
             2: [{"id": 3, "metadata": {"version": "1"}}]}
    requested = []

    def fake_get(url, **kwargs):
        requested.append(kwargs["params"]["page"])
        return _fake_response(200, pages[kwargs["params"]["page"]])

    with patch("httpx.get", side_effect=fake_get):
        results = wiring.build_zenodo().search_depositions("sandbox", "faketoken")

    assert [r["id"] for r in results] == ["1", "2", "3"]
    assert requested == [1, 2]  # stops at the first short page
