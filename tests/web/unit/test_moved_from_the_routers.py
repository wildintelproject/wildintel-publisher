"""What the routers used to check themselves."""
import pytest

from wildintel_publisher.entrypoints import wiring
from wildintel_publisher.modules.files.infrastructure import folder_browser
from wildintel_publisher.shared.errors import InvalidRequest


def test_an_upload_to_s3_needs_a_media_csv(tmp_path):
    with pytest.raises(InvalidRequest, match="no media.csv"):
        wiring.build_s3().start_upload(input_dir=tmp_path, config={})


def test_only_a_folder_that_is_there_is_an_existing_folder(tmp_path):
    (tmp_path / "file.txt").write_text("x")

    assert folder_browser.existing_folder(str(tmp_path)) == tmp_path
    assert folder_browser.existing_folder(str(tmp_path / "file.txt")) is None


def test_a_config_never_written_has_no_saved_file(tmp_path, monkeypatch):
    from wildintel_publisher.shared import folders

    monkeypatch.setattr(folders, "DEFAULT_CONFIG_FILE", tmp_path / "settings.toml")
    monkeypatch.setattr(folders, "CONFIGS_DIR", tmp_path / "configs")
    monkeypatch.setattr(folders, "ACTIVE_CONFIG_POINTER", tmp_path / "active")
    settings = wiring.build_settings()

    assert settings.saved_config_file("default") is None
    settings.load()
    assert settings.saved_config_file("default") == tmp_path / "settings.toml"
