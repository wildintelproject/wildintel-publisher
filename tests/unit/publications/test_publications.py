"""The record of publications: what it keeps of a run and what it gives back for the next version."""
from itertools import count

import pytest

from wildintel_publisher.modules.publications.application.use_cases import PublicationsUseCases
from wildintel_publisher.modules.publications.domain.ports import ProductFacts
from wildintel_publisher.modules.publications.infrastructure.record_files import RecordFiles
from wildintel_publisher.shared.errors import InvalidRequest

FETCH = {"params": {"url": "https://trapper.example", "project_id": 12, "deployment_id": "r1", "clear_cache": True}}


class Sessions:
    def __init__(self):
        self.manifests = {}

    def read_manifest(self, task_id):
        return self.manifests.get(task_id)

    def write_manifest(self, task_id, manifest):
        self.manifests[task_id] = manifest

    def start(self, task_id):
        self.manifests[task_id] = {"source_type": "trapper", "product_type": "camtrapdp", "fetch": FETCH}


class Facts(ProductFacts):
    def __init__(self):
        self.title, self.media = "Project 12", 10

    def metadata(self, input_dir):
        return {"product_type": "camtrapdp", "title": self.title, "version": "1.0"}

    def fields(self, input_dir, section):
        return {"title": self.title, "description": "D"}

    def counts(self, input_dir, product_type):
        return {"media": self.media}


@pytest.fixture
def world(tmp_path):
    sessions, facts, clock = Sessions(), Facts(), count()
    service = PublicationsUseCases(
        RecordFiles(lambda: tmp_path / "publications"), sessions, facts, lambda: f"2026-01-01T00:00:{next(clock):02d}",
    )
    return service, sessions, facts, tmp_path


def zenodo(record_id, environment="production", **extra):
    config = {"repo": "zenodo", "environment": environment, **extra}
    host = "sandbox.zenodo.org" if environment == "sandbox" else "zenodo.org"
    return [config], {"zenodo": {"status": "done", "repo_url": f"https://{host}/records/{record_id}", "doi": f"10.5281/zenodo.{record_id}"}}


def publish(world, task_id, record_id, *, title=None, version="1.0", **kwargs):
    service, sessions, facts, tmp_path = world
    if task_id not in sessions.manifests:
        sessions.start(task_id)
    if title is not None:
        service.note_source_values(task_id, "datapackage", facts.fields(tmp_path, "datapackage"))
        facts.title = title
    return service.record_publication(task_id, tmp_path, *zenodo(record_id, **kwargs), version=version)


def test_a_record_keeps_the_source_the_changes_and_the_version(world):
    record = world[0].get_record(publish(world, "a", 1, title="Lynx in Doñana"))

    assert record["source"] == {"kind": "trapper", "params": {"url": "https://trapper.example", "project_id": 12, "deployment_id": "r1"}}
    assert record["changes"] == {"datapackage": {"title": {"value": "Lynx in Doñana", "source": "Project 12"}}}
    assert record["versions"][0]["counts"] == {"media": 10}
    assert record["versions"][0]["targets"][0]["doi"] == "10.5281/zenodo.1"


def test_what_is_read_again_after_an_edit_does_not_replace_what_the_source_said(world):
    service, sessions, facts, tmp_path = world
    sessions.start("a")
    service.note_source_values("a", "datapackage", {"title": "Project 12"})
    service.note_source_values("a", "datapackage", {"title": "Lynx"})
    facts.title = "Lynx"

    record = service.get_record(service.record_publication("a", tmp_path, *zenodo(1)))

    assert record["changes"]["datapackage"]["title"]["source"] == "Project 12"


def test_a_new_version_follows_the_record_of_the_one_before_it(world):
    service, _, facts, tmp_path = world
    first = publish(world, "a", 1, title="Lynx")
    facts.title, facts.media = "Project 12", 25

    second = publish(world, "b", 2, version="2.0", existing_deposition_id="1")

    assert second == first
    record = service.get_record(first)
    assert [v["version"] for v in record["versions"]] == ["1.0", "2.0"]
    # not edited again in this run: it is still the user's change
    assert record["changes"]["datapackage"]["title"]["value"] == "Lynx"
    assert service.compare(first, tmp_path) == {"previous_version": "2.0", "previous": {"media": 25}, "current": {"media": 25}}


def test_the_changes_go_over_the_source_and_a_change_of_both_is_told(world):
    service = world[0]
    record_id = publish(world, "a", 1, title="Lynx")

    applied = service.apply_changes(record_id, "datapackage", {"title": "Census 2027"})

    assert applied["values"] == {"title": "Lynx"}
    assert applied["conflicts"] == [{"field": "title", "yours": "Lynx", "theirs": "Census 2027", "was": "Project 12"}]


def test_a_rehearsal_in_the_sandbox_is_a_record_apart(world):
    service, sessions, *_ = world
    real = publish(world, "a", 1)
    sessions.start("b")
    service.link_session("b", real)

    rehearsal = publish(world, "b", 2, environment="sandbox")

    assert rehearsal != real
    assert service.get_record(rehearsal)["sandbox"] is True
    assert len(service.get_record(real)["versions"]) == 1


def test_a_linked_session_goes_to_its_record_even_if_nothing_else_ties_them(world):
    service, sessions, *_ = world
    first = publish(world, "a", 1)
    sessions.start("b")
    service.link_session("b", first)

    assert publish(world, "b", 9, version="2.0") == first


def test_a_run_that_released_nothing_is_not_recorded(world):
    service, sessions, _, tmp_path = world
    sessions.start("a")

    assert service.record_publication("a", tmp_path, [{"repo": "zenodo"}], {"zenodo": {"status": "error"}}) is None
    assert service.list_records() == []


def test_something_published_before_is_added_once(world):
    service = world[0]
    found = {"title": "Old", "version": "3.0", "zenodo": {"record_id": "7", "environment": "production", "url": "u", "doi": "d"}}

    record = service.add_published("camtrapdp", found)

    assert (record["title"], record["source"], record["versions"][0]["version"]) == ("Old", None, "3.0")
    with pytest.raises(InvalidRequest):
        service.add_published("camtrapdp", found)
    with pytest.raises(InvalidRequest):
        service.add_published("camtrapdp", {"title": "Nothing"})


def test_forgetting_a_record_and_ids_that_are_not_ones(world):
    service = world[0]
    record_id = publish(world, "a", 1)

    service.forget("../../settings")
    service.forget(record_id)

    assert service.list_records() == []
    with pytest.raises(KeyError):
        service.get_record(record_id)


def test_a_file_that_is_not_a_record_is_left_and_not_listed(world):
    service, _, _, tmp_path = world
    publish(world, "a", 1)
    broken = tmp_path / "publications" / f"{'0' * 32}.json"
    broken.write_text("{not json", encoding="utf-8")

    assert len(service.list_records()) == 1
    assert broken.is_file()
