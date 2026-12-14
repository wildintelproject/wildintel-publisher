"""The folders of the app in the user's system, and the root of the repository, where ``templates/`` is."""
import os
import sys
from pathlib import Path

import platformdirs

APP_NAME = "wildintel-publisher"

# Cuando se ejecuta como un ejecutable PyInstaller (--onefile), __file__ vive
# dentro del directorio temporal de extracción, no junto a templates/ como en
# checkout normal — sys._MEIPASS es la raíz de ese bundle (ver
# --add-data "templates:templates" en el workflow de release).
if getattr(sys, "frozen", False):
    REPO_ROOT = Path(sys._MEIPASS)  # type: ignore[attr-defined]
else:
    # src/wildintel_publisher/shared/folders.py → the repository's root (templates/).
    REPO_ROOT = Path(__file__).resolve().parents[3]


def app_settings_dir(app_name: str = APP_NAME) -> Path:
    """The folder of the settings of the app in the user's system.

    It is where the app has always kept them, and the same as ``typer.get_app_dir`` says: the
    folders of ``platformdirs`` are not the same on macOS and Windows, and the settings of whoever uses the app would be left
    behind. A test holds it equal to it.

    Args:
        app_name: The name of the app; the folder of Linux and macOS is its lowercase, with dashes for spaces.

    Returns:
        The folder, made or not.
    """
    if sys.platform.startswith("win"):
        roaming = os.environ.get("APPDATA")
        return Path(roaming if roaming is not None else Path.home(), app_name)
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / app_name
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"), "-".join(app_name.split()).lower())


DEFAULT_SETTINGS_DIR = app_settings_dir()
DEFAULT_CONFIG_FILE  = DEFAULT_SETTINGS_DIR / "settings.toml"
# Más ficheros de configuración, además del de por defecto: uno por .toml en
# CONFIGS_DIR; cuál se usa lo dice ACTIVE_CONFIG_POINTER (ver active_config_file).
CONFIGS_DIR = DEFAULT_SETTINGS_DIR / "configs"
ACTIVE_CONFIG_POINTER = DEFAULT_SETTINGS_DIR / "active-config"
DEFAULT_CONFIG_ID = "default"


def get_app_documents_dir() -> Path:
    """The root of what the app downloads and prepares.

    Returns:
        ``<Documents>/wildintel-publisher``.
    """
    return Path(platformdirs.user_documents_dir()) / APP_NAME


def get_trapper_output_dir() -> Path:
    """Where a package of Trapper is downloaded by default.

    Returns:
        The folder; it is not made.
    """
    return get_app_documents_dir() / "trapper"


def get_hfh_output_dir() -> Path:
    """Where an export for Hugging Face Hub is prepared by default.

    Returns:
        The folder; it is not made.
    """
    return get_app_documents_dir() / "hfh"


def get_zenodo_output_dir() -> Path:
    """Where a record for Zenodo is prepared by default.

    Returns:
        The folder; it is not made.
    """
    return get_app_documents_dir() / "zenodo"


def get_b2share_output_dir() -> Path:
    """Where a record for B2SHARE is prepared by default.

    Returns:
        The folder; it is not made.
    """
    return get_app_documents_dir() / "b2share"


def get_gbif_output_dir() -> Path:
    """Where the record of a dataset registered in GBIF is kept by default.

    Returns:
        The folder; it is not made.
    """
    return get_app_documents_dir() / "gbif"


def get_software_output_dir() -> Path:
    """Where the repositories of software are cloned by default.

    Returns:
        The folder; it is not made.
    """
    return get_app_documents_dir() / "software"


def get_camtrapdp_archive_output_dir() -> Path:
    """Where a Camtrap DP of a public address is extracted by default.

    Returns:
        The folder; it is not made.
    """
    return get_app_documents_dir() / "camtrapdp-archive"


def default_sessions_dir() -> Path:
    """Where the sessions are kept unless ``GENERAL.sessions_dir`` says otherwise.

    Returns:
        The folder.
    """
    return get_app_documents_dir() / "sessions"


def get_logs_dir() -> Path:
    """Where the log goes: the log folder of the system, which can't be changed.

    Returns:
        The folder.
    """
    return Path(platformdirs.user_log_dir(APP_NAME))


def legacy_logs_dir() -> Path:
    """Where the logs were kept before: beside settings.toml.

    Returns:
        The folder.
    """
    return DEFAULT_SETTINGS_DIR / "logs"


def default_reports_dir() -> Path:
    """Where the reports are kept unless ``GENERAL.reports_dir`` says otherwise.

    Returns:
        The folder.
    """
    return get_app_documents_dir() / "reports"
