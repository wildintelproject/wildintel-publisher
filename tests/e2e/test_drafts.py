"""The record repositories up to the draft, which is downloaded, compared and deleted. Nothing is published."""
import json

import pytest
from typer.testing import CliRunner

from wildintel_publisher.entrypoints.cli.app import app
from wildintel_publisher.modules.products.infrastructure import product

from . import checks, dataset, remote
from .conftest import credentials


@pytest.mark.parametrize("repo", ["zenodo", "b2share"])
def test_a_draft_holds_the_dataset(tmp_path, repo):
    secrets = credentials(repo)
    source = dataset.create(tmp_path / "source")
    product.generate_metadata_json(product.YOLO, source)
    build = tmp_path / "build"
    runner = CliRunner()
    prepared = runner.invoke(app, [repo, "prepare", "--input-dir", str(source), "--output-dir", str(build), "--self-contained"])
    assert prepared.exit_code == 0, prepared.output

    token = secrets[f"WILDINTEL_E2E_{repo.upper()}_TOKEN"]
    upload = [repo, "upload", "--output-dir", str(build), "--environment", "sandbox", "--token", token]
    if repo == "b2share":
        upload += ["--community-id", secrets["WILDINTEL_E2E_B2SHARE_COMMUNITY"]]
    uploaded = runner.invoke(app, upload)
    assert uploaded.exit_code == 0, uploaded.output
    record = json.loads((build / f"{repo}_record.json").read_text(encoding="utf-8"))
    identifier = record["deposition_id" if repo == "zenodo" else "record_id"]
    base, delete = (
        (remote.ZENODO, remote.delete_zenodo_draft) if repo == "zenodo" else (remote.B2SHARE, remote.delete_b2share_draft)
    )
    try:
        download = remote.record_files(base, token, identifier, tmp_path / "download", draft=True)
        checks.checksums_hold(download)
        checks.same_dataset(checks.unpacked(download, tmp_path / "unpacked"), source)
    finally:
        delete(token, identifier)
