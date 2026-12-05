"""The folders of the app in the user's system, and the root of the repository, where ``templates/`` is."""
import sys
from pathlib import Path

import platformdirs
import typer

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
DEFAULT_SETTINGS_DIR = Path(typer.get_app_dir(APP_NAME))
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
