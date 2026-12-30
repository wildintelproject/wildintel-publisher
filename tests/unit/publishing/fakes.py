"""The ports of publishing, in memory: no disk, no network and no SDK. `log` keeps, in order, what was asked of the
repositories."""
from __future__ import annotations

import copy
import uuid
from pathlib import Path

from wildintel_publisher.modules.publishing.domain.ports import RunSettings
from wildintel_publisher.modules.publishing.application.previous_version import PreviousVersionLookup
from wildintel_publisher.modules.publishing.application.publish import PublishingUseCases
from wildintel_publisher.modules.publishing.domain.ports import PublicationFiles
from wildintel_publisher.shared.errors import NotPrepared
from wildintel_publisher.shared.errors import AlreadyRunning

INPUT = Path("/product")
SESSIONS = Path("/sessions")


class MemoryFiles(PublicationFiles):
    def __init__(self) -> None:
        self.files: dict[Path, object] = {}
        self.folders: set[Path] = set()

    def is_file(self, path):
        return path in self.files

    def is_directory(self, path):
        return path in self.folders or any(path in f.parents for f in self.files)

    def is_inside(self, path, folder):
        return path.is_relative_to(folder)

    def make_folder(self, path):
        self.folders.add(path)

    def copy(self, source, target):
        self.files[target] = copy.deepcopy(self.files[source])

    def rename(self, source, target):
        def moved(path):
            return target / path.relative_to(source) if path.is_relative_to(source) else path
        self.files = {moved(f): c for f, c in self.files.items()}
        self.folders = {moved(f) for f in self.folders}

    def remove_tree(self, path):
        self.files = {f: c for f, c in self.files.items() if not f.is_relative_to(path)}
        self.folders = {f for f in self.folders if not f.is_relative_to(path)}

    def read_json(self, path):
        return copy.deepcopy(self.files[path])

    def write_json(self, path, data):
        self.files[path] = copy.deepcopy(data)


class FakeExport:
    def __init__(self, files: MemoryFiles) -> None:
        self.files = files

    def metadata(self, directory):
        if not self.files.is_file(directory / "metadata.json"):
            raise NotPrepared(f"No metadata.json in {directory}.")
        return self.files.read_json(directory / "metadata.json")

    def copy_core(self, source, target, product_type):
        for name in ("metadata.json", "CITATION.cff", "README.md"):
            if self.files.is_file(source / name):
                self.files.copy(source / name, target / name)

    def add_identifier(self, citation, *, value, kind, url, description, allow_as_primary=True):
        if not self.files.is_file(citation):
            return False
        content = self.files.read_json(citation)
        if value in (content.get("doi"), *content.get("identifiers", [])):
            return False
        if allow_as_primary and "doi" not in content:
            content["doi"] = value
        else:
            content.setdefault("identifiers", []).append(value)
        self.files.write_json(citation, content)
        return True

    def set_readme_citation_url(self, readme, url):
        if not self.files.is_file(readme) or self.files.read_json(readme).get("cite") == url:
            return False
        self.files.write_json(readme, {"cite": url})
        return True

    def update_checksums(self, checksums, changed):
        self.files.write_json(checksums, {"hashed": sorted(changed)})
        return True


class Failures:
    """What must go wrong: {("zenodo", "upload"): "message"}; each one happens once."""

    def __init__(self) -> None:
        self.pending: dict[tuple[str, str], str] = {}
        self.log: list[tuple[str, str]] = []

    def call(self, repo: str, action: str) -> None:
        if (repo, action) in self.pending:
            raise RuntimeError(self.pending.pop((repo, action)))
        self.log.append((repo, action))


class FakeRepository:
    def __init__(self, name: str, files: MemoryFiles, calls: Failures) -> None:
        self.name, self.files, self.calls = name, files, calls

    def _prepare(self, input_dir, output_dir):
        self.calls.call(self.name, "prepare")
        metadata = self.files.read_json(input_dir / "metadata.json")
        self.files.write_json(output_dir / "metadata.json", metadata)
        for name in ("CITATION.cff", "README.md", "checksums-sha256.txt"):
            self.files.write_json(output_dir / name, {})

    def copy_prepared_output(self, *, output_dir, target_dir):
        for name in ("CITATION.cff", "README.md"):
            self.files.copy(output_dir / name, target_dir / name)


class FakeHfh(FakeRepository):
    def prepare(self, *, input_dir, output_dir, version, **options):
        self._prepare(input_dir, output_dir)
        self.files.write_json(output_dir / "hfh_record.json", {"version": version})

    def upload(self, build_dir, *, repo_id, **options):
        self.calls.call(self.name, "upload")
        return f"https://huggingface.co/datasets/{repo_id}"

    def tag_release(self, *, repo_id, token, version):
        self.calls.call(self.name, f"tag {version}")

    def release(self, **options):
        self.calls.call(self.name, "release")


class FakeZenodo(FakeRepository):
    def prepare(self, *, input_dir, output_dir, **options):
        self._prepare(input_dir, output_dir)

    def upload(self, build_dir, **options):
        self.calls.call(self.name, "upload")
        self.files.write_json(build_dir / "zenodo_record.json", {
            "deposition_id": 7, "doi": "10.5281/zenodo.7", "record_url": "https://zenodo/7", "published": False,
        })

    def release(self, lock_dir, *, token):
        self.calls.call(self.name, "release")
        record = {**self.files.read_json(lock_dir / "zenodo_record.json"), "published": True}
        self.files.write_json(lock_dir / "zenodo_record.json", record)
        return record


class FakeB2Share(FakeRepository):
    def prepare(self, *, input_dir, output_dir, **options):
        self._prepare(input_dir, output_dir)

    def upload(self, build_dir, **options):
        self.calls.call(self.name, "upload")
        self.files.write_json(build_dir / "b2share_record.json", {
            "record_id": "r1", "pid": "10.23728/b2share.r1", "pid_kind": "doi", "record_url": "https://b2share/r1",
            "published": False,
        })

    def release(self, lock_dir, *, token):
        self.calls.call(self.name, "release")
        record = {**self.files.read_json(lock_dir / "b2share_record.json"), "published": True}
        self.files.write_json(lock_dir / "b2share_record.json", record)
        return record


class FakeGbif:
    def __init__(self, files: MemoryFiles, calls: Failures) -> None:
        self.files, self.calls = files, calls
        self.doi: str | None = None
        self.endpoints: list[str] = []

    def register(self, archive_url, output_dir, **options):
        self.calls.call("gbif", "register")
        self.endpoints.append(archive_url)
        return {"dataset_page_url": "https://gbif/d1", "doi": self.doi}

    def publish_doi_to_hfh(self, *, hfh_output_dir, **options):
        self.calls.call("gbif", "doi to hfh")
        self.files.write_json(hfh_output_dir / "CITATION.cff", {"doi": self.doi})


class FakeSessions:
    """The manifests live in the folder of their session, as on disk: removing it removes them."""

    def __init__(self, files: MemoryFiles) -> None:
        self.files = files
        self.claimed: set[str] = set()

    def claim(self, task_id):
        if task_id in self.claimed:
            raise AlreadyRunning("This session is in use.")
        self.claimed.add(task_id)
        return lambda: self.claimed.discard(task_id)

    def new_task_id(self):
        return str(uuid.uuid4())

    def session_dir(self, task_id):
        return SESSIONS / task_id

    def read_manifest(self, task_id):
        path = self.session_dir(task_id) / "session.json"
        return self.files.read_json(path) if self.files.is_file(path) else None

    def write_manifest(self, task_id, manifest):
        self.files.write_json(self.session_dir(task_id) / "session.json", manifest)


class FakeReports:
    def __init__(self) -> None:
        self.saved: list[dict] = []
        self.broken = False

    def save_publication(self, title, repos, **details):
        if self.broken:
            raise OSError("no space left")
        self.saved.append({"title": title, **details})


class FakePublications:
    def __init__(self, files) -> None:
        self.files, self.recorded, self.broken = files, [], False

    def record_publication(self, session_id, input_dir, configs, statuses, *, version=None, primary_doi_source=None):
        if self.broken:
            raise OSError("no space left")
        done = [c["repo"] for c in configs if statuses[c["repo"]]["status"] == "done"]
        self.recorded.append({"session_id": session_id, "configs": configs, "done": done,
                              "session_there": self.files.is_directory(SESSIONS / session_id)})
        return "r1" if done else None


class FakeConfig:
    def output_dir(self, repo):
        return Path("/out") / repo

    def run_settings(self):
        return RunSettings(hfh=None, zenodo=None, b2share=None)

    def hub_token(self):
        return None

    def default_environment(self, repo):
        return None


class World:
    """The use cases over the fakes, with a product ready to be published."""

    def __init__(self, product_type: str = "camtrapdp") -> None:
        self.files, self.calls, self.reports = MemoryFiles(), Failures(), FakeReports()
        self.files.write_json(INPUT / "metadata.json", {"product_type": product_type, "title": "Wolves", "description": "Camera traps"})
        self.gbif = FakeGbif(self.files, self.calls)
        self.sessions = FakeSessions(self.files)
        self.zenodo = FakeZenodo("zenodo", self.files, self.calls)
        self.publications = FakePublications(self.files)
        self.tasks: dict = {}
        self.running: set = set()
        self.publishing = PublishingUseCases(
            hfh=FakeHfh("hfh", self.files, self.calls), zenodo=self.zenodo,
            b2share=FakeB2Share("b2share", self.files, self.calls), gbif=self.gbif, sessions=self.sessions,
            reports=self.reports, export=FakeExport(self.files), files=self.files, config=FakeConfig(),
            previous=PreviousVersionLookup(None, FakeConfig()), tasks=self.tasks, running=self.running,
            publications=self.publications,
        )

    @property
    def log(self):
        return self.calls.log


HFH = {"repo": "hfh", "repo_id": "org/wolves", "token": "hf-secret", "private": False, "mirror_images": True}
ZENODO = {"repo": "zenodo", "token": "zn-secret", "environment": "sandbox", "mirror_images": True}
B2SHARE = {"repo": "b2share", "token": "b2-secret", "environment": "sandbox", "community_id": "c", "mirror_images": True}
GBIF = {
    "repo": "gbif", "output_dir": "/out/gbif", "environment": "sandbox", "password": "gbif-secret",
    "archive_url": "https://huggingface.co/datasets/org/wolves/resolve/main/camtrapdp.zip",
}


def repos(*chosen: dict) -> list[dict]:
    return [dict(cfg) for cfg in chosen]
