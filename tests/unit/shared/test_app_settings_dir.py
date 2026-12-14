"""The folder of the settings is the one ``typer`` gave it, on each system: whoever uses the app keeps their settings."""
import pytest
import typer

from wildintel_publisher.shared import folders


@pytest.fixture
def system(monkeypatch):
    def set_to(platform: str, **env: str):
        monkeypatch.setattr("sys.platform", platform)
        monkeypatch.setattr("typer._click.utils.WIN", platform.startswith("win"))
        for name in ("APPDATA", "XDG_CONFIG_HOME"):
            monkeypatch.delenv(name, raising=False)
        for name, value in env.items():
            monkeypatch.setenv(name, value)
    return set_to


@pytest.mark.parametrize("platform, env", [
    ("linux", {}),
    ("linux", {"XDG_CONFIG_HOME": "/somewhere/config"}),
    ("darwin", {}),
    ("win32", {"APPDATA": "/Users/u/AppData/Roaming"}),
    ("win32", {}),
])
def test_the_folder_is_the_one_typer_gives(system, platform, env):
    system(platform, **env)
    assert str(folders.app_settings_dir("wildintel-publisher")) == typer.get_app_dir("wildintel-publisher")


def test_a_name_with_spaces_is_lowercased_with_dashes_where_typer_does_it(system):
    system("linux")
    assert str(folders.app_settings_dir("Foo Bar")) == typer.get_app_dir("Foo Bar")


def test_the_folder_of_the_app_is_the_one_of_its_name():
    assert folders.DEFAULT_SETTINGS_DIR == folders.app_settings_dir(folders.APP_NAME)
