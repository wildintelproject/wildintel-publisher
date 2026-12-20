"""#74"""
from types import SimpleNamespace

import pytest

from wildintel_publisher.entrypoints.cli.config_commands import _parse_value
from wildintel_publisher.modules.publishing.application.job import Job
from wildintel_publisher.modules.publishing.domain.plan import SECRET_CFG_KEYS
from wildintel_publisher.modules.settings.infrastructure.schema import GBIFInstallation
from wildintel_publisher.shared.errors import NotPrepared


def test_a_build_folder_that_is_gone_is_said():
    with pytest.raises(NotPrepared, match="zenodo"):
        Job.build_dir(SimpleNamespace(build_dirs={}), "zenodo")


def test_the_gbif_user_is_not_written_to_the_session():
    assert "username" in SECRET_CFG_KEYS


def test_a_list_of_records_is_set_as_json():
    assert _parse_value(list[GBIFInstallation], "[]") == []
