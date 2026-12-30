"""The rules of a publication to several repositories, over ports in memory (see fakes.py)."""
from __future__ import annotations

from pathlib import Path

import asyncio
import threading

from unittest.mock import patch

import pytest

from wildintel_publisher.shared.errors import AlreadyRunning
from wildintel_publisher.shared import background
from tests.unit.publishing.fakes import B2SHARE, GBIF, HFH, INPUT, SESSIONS, ZENODO, World, repos


def publish(world: World, chosen: list[dict], **options) -> str:
    async def run():
        task_id = world.publishing.start(input_dir=INPUT, repos=chosen, **{"primary_doi_source": None, **options})
        background.wait(world.running)
        return task_id
    return asyncio.run(run())


def resume(world: World, task_id: str, chosen: list[dict]) -> None:
    async def run():
        world.publishing.resume(task_id, chosen)
        background.wait(world.running)
    asyncio.run(run())


def actions(world: World, *wanted: str) -> list[tuple[str, str]]:
    return [(repo, action) for repo, action in world.log if action.split()[0] in wanted]


def test_nothing_is_released_before_every_repository_has_its_files():
    world = World()

    task_id = publish(world, repos(ZENODO, B2SHARE, HFH), primary_doi_source="zenodo")

    status = world.publishing.status(task_id)
    assert status["status"] == "done", status
    last_upload = max(i for i, (_, action) in enumerate(world.log) if action == "upload")
    first_release = min(i for i, (_, action) in enumerate(world.log) if action == "release" or action.startswith("tag"))
    assert last_upload < first_release
    assert [repo for repo, _ in actions(world, "release")] == ["zenodo", "b2share", "hfh"]
    assert status["repos"]["zenodo"]["doi"] == "10.5281/zenodo.7"
    assert status["repos"]["b2share"]["pid"] == "10.23728/b2share.r1"


def test_each_repository_is_uploaded_again_once_it_cites_the_others():
    world = World()

    publish(world, repos(ZENODO, HFH), primary_doi_source="zenodo")

    # HFH has the DOI of Zenodo to add; Zenodo has nothing to add, HFH having none.
    assert [repo for repo, _ in actions(world, "upload")] == ["zenodo", "hfh", "hfh"]


def test_a_second_upload_that_failed_after_crossing_is_done_again_on_resume():
    world = World()
    upload, uploads = world.zenodo.upload, []

    def failing_the_second_time(build_dir, **options):
        uploads.append(build_dir)
        if len(uploads) == 2:
            raise RuntimeError("the network is gone")
        return upload(build_dir, **options)

    world.zenodo.upload = failing_the_second_time
    task_id = publish(world, repos(ZENODO, B2SHARE))
    assert world.publishing.status(task_id)["status"] == "error"
    assert actions(world, "release") == []

    resume(world, task_id, repos(ZENODO, B2SHARE))

    assert world.publishing.status(task_id)["status"] == "done"
    assert len(uploads) == 3


@pytest.mark.parametrize("product_type, primary", [("yolo", "zenodo"), ("camtrapdp", None)])
def test_the_primary_doi_is_zenodos_without_being_told_except_for_a_camtrap_dp(product_type, primary):
    world = World(product_type)
    world.calls.pending[("zenodo", "release")] = "stop here, with the session kept"

    task_id = publish(world, repos(ZENODO, HFH))

    assert world.sessions.read_manifest(task_id)["primary_doi_source"] == primary


def test_a_software_is_not_accepted_by_hugging_face():
    world = World("software")

    task_id = publish(world, repos(HFH))

    status = world.publishing.status(task_id)
    assert status["status"] == "error"
    assert "does not accept 'software'" in status["error"]
    assert world.log == []


def test_a_dry_run_prepares_everything_and_touches_no_repository():
    world = World()

    task_id = publish(world, repos(ZENODO, B2SHARE, HFH), primary_doi_source="zenodo", dry_run=True)

    status = world.publishing.status(task_id)
    assert status["status"] == "done", status
    assert {action for _, action in world.log} == {"prepare"}
    assert status["repos"]["zenodo"]["doi"].startswith("10.0000/dry-run")
    assert world.reports.saved[0]["dry_run"] is True


def test_a_finished_run_removes_its_session_and_keeps_its_report():
    world = World()

    task_id = publish(world, repos(ZENODO))

    assert not world.files.is_directory(SESSIONS / task_id)
    assert world.reports.saved[0]["title"] == "Publication of Wolves"


def test_what_is_released_is_recorded_without_secrets_while_the_session_is_still_there():
    world = World()

    task_id = publish(world, repos(ZENODO, HFH))

    recorded = world.publications.recorded[0]
    assert (recorded["session_id"], recorded["done"], recorded["session_there"]) == (task_id, ["zenodo", "hfh"], True)
    assert not any("token" in cfg for cfg in recorded["configs"])
    assert world.tasks[task_id]["record_id"] == "r1"


def test_a_dry_run_is_not_recorded():
    world = World()

    publish(world, repos(ZENODO), dry_run=True)

    assert world.publications.recorded == []


def test_a_record_that_cannot_be_written_is_told_and_does_not_break_the_publication():
    world = World()
    world.publications.broken = True

    task_id = publish(world, repos(ZENODO))

    assert world.tasks[task_id]["status"] == "done"
    assert world.tasks[task_id]["record_error"] == "no space left"


def test_an_upload_that_fails_releases_nothing_and_leaves_a_session_without_secrets():
    world = World()
    world.calls.pending[("hfh", "upload")] = "the Hub is down"

    task_id = publish(world, repos(ZENODO, HFH))

    status = world.publishing.status(task_id)
    assert (status["status"], status["error"]) == ("error", "the Hub is down")
    assert status["repos"]["hfh"]["status"] == "error"
    assert not actions(world, "release", "tag")
    manifest = world.sessions.read_manifest(task_id)
    assert manifest["status"] == "error"
    assert "secret" not in str(manifest)


def test_resuming_does_not_upload_again_what_was_already_uploaded():
    world = World()
    world.calls.pending[("hfh", "upload")] = "the Hub is down"
    task_id = publish(world, repos(ZENODO, HFH), primary_doi_source="zenodo")
    world.log.clear()

    resume(world, task_id, repos(ZENODO, HFH))

    assert world.publishing.status(task_id)["status"] == "done"
    assert ("zenodo", "upload") not in world.log and ("zenodo", "prepare") not in world.log
    assert ("zenodo", "release") in world.log and ("hfh", "release") in world.log


def test_resuming_after_a_failed_release_does_not_release_twice():
    world = World()
    world.calls.pending[("b2share", "release")] = "moderation is closed"
    task_id = publish(world, repos(ZENODO, B2SHARE))
    assert actions(world, "release") == [("zenodo", "release")]
    world.log.clear()

    resume(world, task_id, repos(ZENODO, B2SHARE))

    assert world.publishing.status(task_id)["status"] == "done"
    assert world.log == [("b2share", "release")]


@pytest.mark.parametrize("chosen", [repos(HFH, ZENODO), repos(ZENODO)])
def test_a_run_is_resumed_only_with_its_own_repositories_in_their_order(chosen):
    world = World()
    world.calls.pending[("hfh", "upload")] = "the Hub is down"
    task_id = publish(world, repos(ZENODO, HFH))

    with pytest.raises(RuntimeError, match="same order"):
        world.publishing.resume(task_id, chosen)


def test_there_is_nothing_to_resume_without_a_session():
    with pytest.raises(RuntimeError, match="No interrupted publish session"):
        World().publishing.resume("unknown", repos(ZENODO))


def test_stopping_leaves_nothing_released_and_a_session_to_go_on_from():
    world = World()
    upload = world.zenodo.upload

    def upload_then_press_stop(build_dir, **options):
        upload(build_dir, **options)
        assert world.publishing.cancel(next(iter(world.tasks)))

    world.zenodo.upload = upload_then_press_stop
    task_id = publish(world, repos(ZENODO, HFH))

    assert world.publishing.status(task_id)["status"] == "cancelled"
    assert world.log == [("zenodo", "prepare"), ("zenodo", "upload")]
    assert world.sessions.read_manifest(task_id)["status"] == "cancelled"
    assert world.reports.saved == []

    world.zenodo.upload = upload
    resume(world, task_id, repos(ZENODO, HFH))
    assert world.publishing.status(task_id)["status"] == "done"
    assert world.log.count(("zenodo", "upload")) == 1


def test_a_run_that_is_not_going_cannot_be_stopped():
    world = World()
    task_id = publish(world, repos(ZENODO))

    assert world.publishing.cancel(task_id) is False
    assert world.publishing.cancel("unknown") is False


def test_a_report_that_cannot_be_written_does_not_break_the_publication():
    world = World()
    world.reports.broken = True

    task_id = publish(world, repos(ZENODO))

    assert world.publishing.status(task_id)["status"] == "done"


def test_the_doi_of_gbif_reaches_hugging_face_before_its_tag_and_gbif_ends_pointing_at_the_tag():
    world = World()
    world.gbif.doi = "10.15468/gbif1"

    task_id = publish(world, repos(HFH, GBIF))

    status = world.publishing.status(task_id)
    assert status["status"] == "done", status
    tag = next(i for i, (_, action) in enumerate(world.log) if action.startswith("tag"))
    assert world.log.index(("gbif", "doi to hfh")) < tag
    assert world.gbif.endpoints[-1].endswith("/resolve/1.0/camtrapdp.zip")
    assert status["repos"]["gbif"]["doi_synced_to_hfh"] and status["repos"]["gbif"]["archive_repointed_to_tag"]


def test_what_is_extra_of_gbif_failing_does_not_fail_the_run():
    world = World()
    world.gbif.doi = "10.15468/gbif1"
    world.calls.pending[("gbif", "doi to hfh")] = "no"

    task_id = publish(world, repos(HFH, GBIF))

    status = world.publishing.status(task_id)
    assert status["status"] == "done", status
    assert status["repos"]["gbif"]["doi_synced_to_hfh"] is False


def test_gbif_only_takes_a_camtrap_dp():
    world = World("yolo")

    task_id = publish(world, repos(GBIF))

    assert "only accepts Camtrap DP" in world.publishing.status(task_id)["error"]


@pytest.mark.parametrize("second", ["start", "resume"])
def test_a_run_that_is_going_is_not_started_again(second):
    world = World()
    chosen = repos(ZENODO)
    gate = threading.Event()  # holds the first run until the second one has been refused, however slow this machine is
    make_folder = world.files.make_folder

    def held(path):
        assert gate.wait(10)
        return make_folder(path)

    world.files.make_folder = held

    async def run():
        task_id = world.publishing.start(input_dir=INPUT, repos=chosen, primary_doi_source=None, task_id="one")
        with pytest.raises(AlreadyRunning):
            if second == "start":
                world.publishing.start(input_dir=INPUT, repos=chosen, primary_doi_source=None, task_id=task_id)
            else:
                world.publishing.resume(task_id, chosen)
        assert len(world.running) == 1
        gate.set()
        background.wait(world.running)

    asyncio.run(run())

    assert world.publishing.status("one")["status"] == "done"


def test_a_session_that_cannot_be_prepared_ends_the_run_instead_of_leaving_it_running():
    world = World()

    def full_disk(path):
        raise OSError("No space left on device")

    world.files.make_folder = full_disk

    task_id = publish(world, repos(ZENODO))

    status = world.publishing.status(task_id)
    assert status["status"] == "error" and "No space left" in status["error"], status
    assert status["finished_at"]
    assert world.reports.saved
    assert world.log == []


def test_a_resume_that_cannot_restore_its_folders_does_not_overwrite_them():
    world = World()
    world.calls.pending[("hfh", "upload")] = "stop here, with the session kept"
    task_id = publish(world, repos(ZENODO, HFH))
    kept = world.sessions.read_manifest(task_id)
    assert kept["build_dirs"]

    def unreadable(path):
        raise OSError("Input/output error")

    world.files.is_directory = unreadable

    resume(world, task_id, repos(ZENODO, HFH))

    assert world.publishing.status(task_id)["status"] == "error"
    assert world.sessions.read_manifest(task_id)["build_dirs"] == kept["build_dirs"]


def test_a_run_that_is_going_is_not_discarded():
    world = World()
    discarded = []
    world.sessions.discard_session = discarded.append
    # The upload is held, so that the run is still going when the discard is asked.
    asked = threading.Event()
    upload = world.zenodo.upload

    def upload_once_asked(build_dir, **options):
        asked.wait(10)
        upload(build_dir, **options)

    world.zenodo.upload = upload_once_asked

    async def run():
        task_id = world.publishing.start(input_dir=INPUT, repos=repos(ZENODO), primary_doi_source=None)
        with pytest.raises(AlreadyRunning):
            world.publishing.discard_session(task_id)
        assert discarded == []
        asked.set()
        background.wait(world.running)
        return task_id

    task_id = asyncio.run(run())
    world.publishing.discard_session(task_id)

    assert discarded == [task_id]


def test_a_run_whose_session_is_in_use_elsewhere_is_not_started():
    world = World()
    world.sessions.claimed.add("one")

    with pytest.raises(AlreadyRunning):
        publish(world, repos(ZENODO), task_id="one")
    with pytest.raises(AlreadyRunning):
        resume(world, "one", repos(ZENODO))

    assert world.publishing.status("one") is None


def test_the_claim_on_the_session_ends_with_the_run():
    world = World()

    publish(world, repos(ZENODO))

    assert world.sessions.claimed == set()


def test_a_run_that_cannot_start_is_not_left_as_going():
    world = World()

    # No thread can be started, so there is nowhere to run it.
    with patch.object(background.threading.Thread, "start", side_effect=RuntimeError("no thread")), pytest.raises(RuntimeError):
        world.publishing.start(input_dir=INPUT, repos=repos(ZENODO), primary_doi_source=None, task_id="one")

    assert world.publishing.status("one") is None
    assert world.sessions.claimed == set()


def test_an_input_for_the_next_repository_that_was_cut_is_built_again(monkeypatch):
    from tests.unit.publishing.fakes import FakeExport, FakeHfh

    world, given = World(), []
    copy_core, prepare = FakeExport.copy_core, FakeHfh.prepare

    def cut_the_first_time(self, source, target, product_type):
        monkeypatch.setattr(FakeExport, "copy_core", copy_core)
        self.files.copy(source / "metadata.json", target / "metadata.json")
        raise RuntimeError("the disk is full")

    def noting(self, *, input_dir, **options):
        given.append((input_dir.name, self.files.is_file(input_dir / "CITATION.cff")))
        return prepare(self, input_dir=input_dir, **options)

    monkeypatch.setattr(FakeExport, "copy_core", cut_the_first_time)
    monkeypatch.setattr(FakeHfh, "prepare", noting)
    task_id = publish(world, repos(ZENODO, HFH))
    assert world.publishing.status(task_id)["status"] == "error"

    resume(world, task_id, repos(ZENODO, HFH))

    assert world.publishing.status(task_id)["status"] == "done"
    assert given == [("chain-after-zenodo", True)]
    assert [repo for repo, action in actions(world, "upload")].count("zenodo") == 1


def test_a_dry_run_leaves_the_record_of_a_real_publication_as_it_is():
    world = World()
    real = {"deposition_id": 1, "doi": "10.5281/zenodo.1", "published": False}
    record = Path("/out/zenodo") / "zenodo_record.json"
    world.files.make_folder(record.parent)
    world.files.write_json(record, real)

    publish(world, repos({**ZENODO, "output_dir": "/out/zenodo"}), dry_run=True)

    assert world.files.read_json(record) == real


def test_a_dry_run_fills_an_output_folder_with_no_real_record():
    world = World()

    for _ in range(2):  # the second finds the made-up record of the first
        publish(world, repos({**ZENODO, "output_dir": "/out/zenodo"}), dry_run=True)

    assert world.files.read_json(Path("/out/zenodo") / "zenodo_record.json")["published"] is True


def test_a_gbif_doi_that_could_not_reach_hugging_face_is_tried_again_on_resume():
    world = World()
    world.gbif.doi = "10.21373/abc"
    chosen = repos(ZENODO, HFH, GBIF)
    tried, uploads = [], []
    write, call = world.gbif.publish_doi_to_hfh, world.calls.call

    def fails_once(**options):
        tried.append(1)
        if len(tried) == 1:
            raise RuntimeError("Hub down")
        write(**options)

    def second_hfh_upload_fails(repo, action):
        if (repo, action) == ("hfh", "upload"):
            uploads.append(1)
            if len(uploads) == 2:  # the upload with the DOIs of the others, after GBIF's
                raise RuntimeError("Hub down again")
        call(repo, action)

    world.gbif.publish_doi_to_hfh, world.calls.call = fails_once, second_hfh_upload_fails
    task_id = publish(world, chosen, primary_doi_source="zenodo")
    assert world.publishing.status(task_id)["status"] == "error"

    resume(world, task_id, chosen)

    assert len(tried) == 2
    assert world.publishing.status(task_id)["repos"]["gbif"]["doi_synced_to_hfh"] is True
