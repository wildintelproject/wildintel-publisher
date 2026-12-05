"""Names inside a zip, reports kept at once, and an environment left unset."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from wildintel_publisher.modules.reports.infrastructure.report_files import ReportFiles
from wildintel_publisher.modules.settings.infrastructure.schema import ZenodoSettings
from wildintel_publisher.shared.archives import member_path
from wildintel_publisher.shared.errors import InvalidProduct


@pytest.mark.parametrize("name", ["../out.txt", "a/../../out.txt", "/etc/passwd"])
def test_a_zip_entry_cannot_leave_its_folder(tmp_path, name):
    with pytest.raises(InvalidProduct):
        member_path(tmp_path / "target", name)


def test_a_zip_entry_goes_inside_its_folder(tmp_path):
    assert member_path(tmp_path, "images/train/a.jpg") == tmp_path / "images" / "train" / "a.jpg"


def test_reports_kept_at_once_never_share_a_file(tmp_path):
    files = ReportFiles(lambda: tmp_path)
    report = {"created_at": "2026-10-21T10:15:00+00:00"}

    with ThreadPoolExecutor(8) as pool:
        ids = list(pool.map(lambda _: files.keep(report, "publication", "ds"), range(40)))

    assert len(set(ids)) == 40 and len(files.all()) == 40
    assert ids[0].startswith("20261021-101500_publication_ds")


def test_without_an_environment_the_sandbox_one_is_read():
    settings = ZenodoSettings(environment=None, sandbox_token="x")

    assert settings.value_for("token") == "x"
