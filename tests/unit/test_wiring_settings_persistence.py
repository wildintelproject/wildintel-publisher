"""The settings are written by the settings module alone: the wiring saves them through ``config.save_settings``."""
from pathlib import Path

import wildintel_publisher.entrypoints.wiring as wiring

WIRING = Path(wiring.__file__).parent


def test_the_wiring_does_not_write_toml_by_itself():
    offenders = [
        path.name for path in WIRING.glob("*.py")
        if "dynaconf" in path.read_text(encoding="utf-8") or "toml_loader" in path.read_text(encoding="utf-8")
    ]
    assert offenders == []
