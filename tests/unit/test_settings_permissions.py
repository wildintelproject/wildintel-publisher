"""A settings file holds tokens: only its owner reads it."""
import os
import sys

import pytest

from wildintel_publisher.modules.settings.infrastructure.toml_files import TomlSettingsFiles

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions")


def _files(tmp_path):
    return TomlSettingsFiles(lambda: tmp_path / "settings.toml", lambda: tmp_path / "configs", lambda: tmp_path / "active")


def test_a_settings_file_is_created_private(tmp_path):
    files, before = _files(tmp_path), os.umask(0o022)
    try:
        files.write(tmp_path / "configs" / "other.toml", files.defaults())
    finally:
        os.umask(before)

    assert (tmp_path / "configs" / "other.toml").stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("action", ["read", "write"])
def test_one_readable_by_others_is_closed(tmp_path, action):
    files, path = _files(tmp_path), tmp_path / "settings.toml"
    files.write(path, files.defaults())
    path.chmod(0o644)

    files.read(path) if action == "read" else files.write(path, files.defaults())

    assert path.stat().st_mode & 0o777 == 0o600
