"""The app's settings, for the entry points and the wiring — and, until they are separated and given what they need, for
the pending modules. No separated module asks for it."""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from wildintel_publisher.entrypoints.wiring.settings import (  # noqa: F401
    build_settings,
)
from wildintel_publisher.modules.settings.domain.models import (  # noqa: F401
    ConfigInfo,
)
from wildintel_publisher.modules.settings.infrastructure.schema import (  # noqa: F401
    Author,
    B2ShareSettings,
    CamtrapDPSettings,
    GBIFInstallation,
    GBIFSettings,
    GeneralSettings,
    HFHSettings,
    LogLevel,
    Organization,
    ProductSettings,
    S3Remote,
    S3Settings,
    Settings,
    TrapperSettings,
    AgoutiSettings,
    ZenodoSettings,
    slug_to_dataset_name,
)
from wildintel_publisher.shared import (  # noqa: F401
    logging_setup,
)
from wildintel_publisher.shared.folders import (  # noqa: F401
    ACTIVE_CONFIG_POINTER,
    APP_NAME,
    CONFIGS_DIR,
    DEFAULT_CONFIG_FILE,
    DEFAULT_CONFIG_ID,
    DEFAULT_SETTINGS_DIR,
    REPO_ROOT,
    default_reports_dir,
    default_sessions_dir,
    get_app_documents_dir,
    get_b2share_output_dir,
    get_camtrapdp_archive_output_dir,
    get_gbif_output_dir,
    get_hfh_output_dir,
    get_logs_dir,
    get_software_output_dir,
    get_trapper_output_dir,
    get_zenodo_output_dir,
    legacy_logs_dir,
)


def load_settings(config_file: Path | None = None) -> Settings:
    """The settings of a configuration. See ``SettingsService``.

    Args:
        config_file: The configuration file; the active one by default.

    Returns:
        Them.
    """
    return build_settings().load(config_file)


def save_settings(new: Settings, config_file: Path | None = None) -> None:
    """Writes the settings of a configuration. See ``SettingsService``.

    Args:
        new: The settings, whole.
        config_file: The configuration file; the active one by default.
    """
    build_settings().save(new, config_file)


def active_config_id() -> str:
    """The configuration in use. See ``SettingsService``.

    Returns:
        Its id.
    """
    return build_settings().active_config_id()


def active_config_file() -> Path:
    """The file of the configuration in use. See ``SettingsService``.

    Returns:
        Its path.
    """
    return build_settings().active_config_file()


def list_configs() -> list[ConfigInfo]:
    """The configurations there are. See ``SettingsService``.

    Returns:
        Them.
    """
    return build_settings().list_configs()


def create_config(name: str) -> str:
    """Makes a configuration. See ``SettingsService``.

    Args:
        name: Its name.

    Returns:
        Its id.
    """
    return build_settings().create_config(name)


def set_active_config(config_id: str) -> None:
    """Puts a configuration to use. See ``SettingsService``.

    Args:
        config_id: Its id.
    """
    build_settings().set_active_config(config_id)


def config_file_for(config_id: str) -> Path:
    """The file of a configuration. See ``SettingsService``.

    Args:
        config_id: Its id.

    Returns:
        Its path.
    """
    return build_settings().config_file_for(config_id)


def reports_dir(settings: Settings | None = None) -> Path:
    """Where the reports are kept. See ``SettingsService``.

    Args:
        settings: The settings; those in use by default.

    Returns:
        The folder.
    """
    return build_settings().reports_dir(settings)


def get_sessions_dir(settings: Settings | None = None) -> Path:
    """Where the sessions are kept. See ``SettingsService``.

    Args:
        settings: The settings; those in use by default.

    Returns:
        The folder.
    """
    return build_settings().sessions_dir(settings)


logging_setup.level_from(lambda: load_settings().GENERAL.log_level)


_settings: Settings | None = None

if TYPE_CHECKING:
    settings: Settings


def __getattr__(name: str) -> Settings:
    """``settings``: the settings as they were when it was first asked for, read then and not on import.

    The command line takes the defaults of its options from it, so it reads it as it is defined; the web app, which reads
    the settings on each call, never asks, and importing this module does not touch the disk.

    Args:
        name: What is asked for.

    Returns:
        The settings, the same object each time.

    Raises:
        AttributeError: It is not ``settings``.
    """
    global _settings
    if name != "settings":
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    if _settings is None:
        _settings = load_settings()
    return _settings
