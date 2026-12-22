"""The record of where each public image went when the images are uploaded to a bucket."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from unittest.mock import MagicMock, patch

from wildintel_publisher.entrypoints import wiring
from wildintel_publisher.modules.products.domain.envelope import GENERATED_FILENAMES, MEDIA_MANIFEST_FILENAME
from wildintel_publisher.modules.products.domain.tables import image_bucket


def package(root: Path) -> Path:
    root.mkdir(parents=True)
    (root / "a.jpg").write_bytes(b"same-bytes")
    (root / "b.jpg").write_bytes(b"same-bytes")
    # Already brought in, as an earlier download leaves it: the address in media.csv is not fetched again.
    placed = root / "images" / image_bucket("c.jpg")
    placed.mkdir(parents=True)
    (placed / "c.jpg").write_bytes(b"other-bytes")
    (root / "media.csv").write_text(
        "mediaID,fileName,filePath,filePublic\n"
        "m1,a.jpg,a.jpg,true\n"
        "m2,b.jpg,b.jpg,true\n"
        "m3,c.jpg,https://trapper.example/c.jpg?rt=secret-token,true\n"
        "m4,d.jpg,d.jpg,true\n"
        "m5,e.jpg,e.jpg,false\n",
        encoding="utf-8",
    )
    return root


def upload(root: Path, **options) -> dict:
    with patch("wildintel_publisher.modules.s3.infrastructure.boto_store.boto3.client", return_value=MagicMock()):
        return wiring.build_s3().run_upload(
            input_dir=root, bucket="b", access_key="k", secret_key="s", public_base_url="https://public.test", **options,
        )


def read_manifest(root: Path) -> dict:
    return json.loads((root / MEDIA_MANIFEST_FILENAME).read_text(encoding="utf-8"))


def test_the_upload_writes_where_each_public_image_went(tmp_path: Path) -> None:
    root = package(tmp_path / "p")
    upload(root)
    manifest = read_manifest(root)
    by_id = {e["media_id"]: e for e in manifest["media"]}
    assert list(by_id) == ["m1", "m2", "m3", "m4"], "the private image is not in it"
    sha1 = hashlib.sha1(b"same-bytes").hexdigest()
    assert by_id["m1"]["sha1"] == sha1 and by_id["m1"]["sha256"] == hashlib.sha256(b"same-bytes").hexdigest()
    assert by_id["m1"]["public_url"] == f"https://public.test/{sha1[:2]}/{sha1[2:4]}/{sha1}" == by_id["m2"]["public_url"]
    assert [by_id[m]["status"] for m in ("m1", "m2", "m3", "m4")] == ["uploaded", "duplicate", "uploaded", "failed"]
    assert by_id["m4"]["public_url"] is None and by_id["m4"]["reason"]
    assert manifest["summary"] == {"uploaded": 2, "duplicate": 1, "failed": 1}


def test_the_source_is_kept_without_its_token(tmp_path: Path) -> None:
    root = package(tmp_path / "p")
    upload(root)
    text = (root / MEDIA_MANIFEST_FILENAME).read_text(encoding="utf-8")
    assert "secret-token" not in text
    assert {e["media_id"]: e["source"] for e in read_manifest(root)["media"]}["m3"] == "https://trapper.example/c.jpg"


def test_what_the_manifest_says_is_what_media_csv_says_now(tmp_path: Path) -> None:
    root = package(tmp_path / "p")
    upload(root)
    rows = [line.split(",") for line in (root / "media.csv").read_text(encoding="utf-8").splitlines()[1:]]
    now = {r[0]: r[2] for r in rows}
    for entry in read_manifest(root)["media"]:
        if entry["public_url"]:
            assert now[entry["media_id"]] == entry["public_url"]


def test_a_dry_run_leaves_no_manifest(tmp_path: Path) -> None:
    root = package(tmp_path / "p")
    upload(root, dry_run=True)
    assert not (root / MEDIA_MANIFEST_FILENAME).exists()


def test_the_manifest_is_published_loose_beside_the_package() -> None:
    assert MEDIA_MANIFEST_FILENAME in GENERATED_FILENAMES
