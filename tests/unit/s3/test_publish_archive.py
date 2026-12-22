"""Hosting the zip that GBIF reads in a bucket of its own: where it goes, what stops it, and that it is never overwritten."""
from __future__ import annotations

import csv
import json
import shutil
import zipfile
from pathlib import Path

import pytest
from botocore.exceptions import ClientError

from wildintel_publisher.modules.products.infrastructure.package_media import FilePackageMedia
from wildintel_publisher.modules.s3.application.use_cases import S3UseCases
from wildintel_publisher.modules.s3.domain.objects import Connection, Remote
from wildintel_publisher.modules.s3.domain.ports import ObjectStore, Retries, S3Config
from wildintel_publisher.modules.s3.infrastructure import boto_store
from wildintel_publisher.shared.errors import AlreadyPublished, InvalidValue

EXAMPLE = Path(__file__).resolve().parents[3] / "examples" / "camtrapdp" / "basic"


class FakeStore(ObjectStore):
    def __init__(self, existing: set[str] | None = None) -> None:
        self.existing = existing or set()
        self.uploaded: dict[str, bytes] = {}
        self.connections: list[Connection] = []

    def check_bucket(self, connection: Connection) -> None:
        pass

    def exists(self, connection: Connection, key: str) -> bool:
        return key in self.existing

    def uploader(self, connection: Connection, retries: Retries):
        self.connections.append(connection)

        def upload(path: Path, key: str) -> None:
            self.uploaded[key] = path.read_bytes()

        return upload


class FakeConfig(S3Config):
    def __init__(self, *remotes: Remote) -> None:
        self._remotes = list(remotes)

    def remotes(self) -> list[Remote]:
        return self._remotes

    def retries(self) -> Retries:
        return Retries(1, 0.0, 1)

    def environment_credentials(self) -> tuple[str | None, str | None]:
        return None, None


def use_cases(store: FakeStore, *remotes: Remote) -> S3UseCases:
    return S3UseCases(FakeConfig(*remotes), store, FilePackageMedia(), {})


def hosted_package(root: Path, *, keep_local: bool = False, version: str | None = "1.0") -> Path:
    """The example, with its images hosted: every filePath a public address."""
    shutil.copytree(EXAMPLE, root, ignore=shutil.ignore_patterns("images", "metadata.json", "README.md"))
    with (root / "media.csv").open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        fields, rows = list(reader.fieldnames or []), list(reader)
    for i, row in enumerate(rows):
        if not (keep_local and i == 0):
            row["filePath"] = f"https://media.test/{row['fileName']}"
    with (root / "media.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    datapackage = json.loads((root / "datapackage.json").read_text(encoding="utf-8"))
    if version is None:
        datapackage.pop("version", None)
    else:
        datapackage["version"] = version
    (root / "datapackage.json").write_text(json.dumps(datapackage), encoding="utf-8")
    return root


def publish(cases: S3UseCases, package: Path, **options):
    return cases.publish_archive(
        input_dir=package, bucket="archives", access_key="k", secret_key="s", prefix="gbif",
        public_base_url="https://data.test", **options,
    )


def test_the_zip_goes_to_a_folder_of_its_dataset_and_version(tmp_path: Path) -> None:
    store = FakeStore()
    result = publish(use_cases(store), hosted_package(tmp_path / "p"))
    assert result["key"] == "gbif/wildintel-publisher-camtrapdp-example/1.0/camtrapdp-remote.zip"
    assert result["url"] == f"https://data.test/{result['key']}" and result["uploaded"] and not result["already_there"]
    assert list(store.uploaded) == [result["key"]] and store.connections[0].bucket == "archives"


def test_what_is_hosted_is_what_gbif_reads(tmp_path: Path) -> None:
    store = FakeStore()
    result = publish(use_cases(store), hosted_package(tmp_path / "p"))
    archive = tmp_path / "got.zip"
    archive.write_bytes(store.uploaded[result["key"]])
    with zipfile.ZipFile(archive) as zf:
        names = zf.namelist()
        roots = {n.split("/")[0] for n in names}
        assert roots == {"camtrapdp-remote"}, "GBIF takes exactly one root folder"
        datapackage = json.loads(zf.read("camtrapdp-remote/datapackage.json"))
        media = zf.read("camtrapdp-remote/media.csv").decode("utf-8")
    assert datapackage["gbifIngestion"]["observationLevel"] in ("event", "media")
    assert "https://media.test/" in media and "images/" not in media


def test_the_package_is_left_as_it_was(tmp_path: Path) -> None:
    package = hosted_package(tmp_path / "p")
    before = {p.name: p.read_bytes() for p in package.iterdir()}
    publish(use_cases(FakeStore()), package)
    assert {p.name: p.read_bytes() for p in package.iterdir()} == before


def test_a_version_is_never_overwritten(tmp_path: Path) -> None:
    key = "gbif/wildintel-publisher-camtrapdp-example/1.0/camtrapdp-remote.zip"
    store = FakeStore({key})
    with pytest.raises(AlreadyPublished, match="already there"):
        publish(use_cases(store), hosted_package(tmp_path / "p"))
    assert store.uploaded == {}


def test_a_dry_run_builds_and_checks_but_uploads_nothing(tmp_path: Path) -> None:
    key = "gbif/wildintel-publisher-camtrapdp-example/1.0/camtrapdp-remote.zip"
    store = FakeStore({key})
    result = publish(use_cases(store), hosted_package(tmp_path / "p"), dry_run=True)
    assert result["uploaded"] is False and result["already_there"] is True and store.uploaded == {}


def test_an_archive_gbif_would_empty_is_not_hosted(tmp_path: Path) -> None:
    store = FakeStore()
    with pytest.raises(InvalidValue, match="refused or emptied by GBIF"):
        publish(use_cases(store), hosted_package(tmp_path / "p", keep_local=True))
    assert store.uploaded == {}


def test_without_a_version_there_is_no_folder_for_it(tmp_path: Path) -> None:
    with pytest.raises(InvalidValue, match="name and a version"):
        publish(use_cases(FakeStore()), hosted_package(tmp_path / "p", version=None))


def test_a_name_that_leaves_its_folder_is_refused(tmp_path: Path) -> None:
    package = hosted_package(tmp_path / "p", version="../x")
    with pytest.raises(InvalidValue, match="cannot be a folder"):
        publish(use_cases(FakeStore()), package)


def test_a_remote_of_images_is_not_used_for_archives_nor_the_other_way() -> None:
    images = Remote(id="i", name="Images", kind="images", bucket="public", access_key="k", secret_key="s")
    archives = Remote(id="a", name="Archives", kind="archives", bucket="data", access_key="k", secret_key="s")
    cases = use_cases(FakeStore(), images, archives)
    assert cases.remote_upload_config("a", "archives")["bucket"] == "data"
    with pytest.raises(InvalidValue, match="holds images, not archives"):
        cases.remote_upload_config("i", "archives")
    with pytest.raises(InvalidValue, match="holds archives, not images"):
        cases.remote_upload_config("a", "images")
    assert [r["kind"] for r in cases.list_remotes()] == ["images", "archives"]


@pytest.mark.parametrize("status, code, there", [(404, "404", False), (404, "NoSuchKey", False), (200, "", True)])
def test_exists_reads_the_answer_of_the_bucket(monkeypatch, status, code, there) -> None:
    class Client:
        def head_object(self, **_):
            if status == 200:
                return {}
            raise ClientError({"Error": {"Code": code}, "ResponseMetadata": {"HTTPStatusCode": status}}, "HeadObject")

    monkeypatch.setattr(boto_store, "_client", lambda connection: Client())
    assert boto_store.BotoStore().exists(Connection(bucket="b", access_key="k", secret_key="s"), "a/b") is there
