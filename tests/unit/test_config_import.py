"""Importing the settings module reads nothing: ``settings`` is read when it is first asked for."""
import importlib
import sys


def test_importing_config_does_not_read_settings_and_asking_for_settings_does(monkeypatch):
    # a fresh copy of the module, put back as it was when the test ends
    monkeypatch.delitem(sys.modules, "wildintel_publisher.entrypoints.config", raising=False)
    config = importlib.import_module("wildintel_publisher.entrypoints.config")
    assert config._settings is None
    first = config.settings
    assert config._settings is first and config.settings is first
    assert type(first) is config.Settings
