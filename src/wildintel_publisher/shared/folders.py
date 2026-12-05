"""The folders of the app in the user's system, and the repository's root (templates/)."""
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
    """<Documents>/wildintel-publisher — raíz de los paquetes Camtrap DP descargados."""
    return Path(platformdirs.user_documents_dir()) / APP_NAME


def get_trapper_output_dir() -> Path:
    """Directorio por defecto donde 'trapper download' descarga y extrae el paquete Camtrap DP."""
    return get_app_documents_dir() / "trapper"


def get_hfh_output_dir() -> Path:
    """Directorio por defecto donde 'hfh prepare' prepara el export para HuggingFace Hub."""
    return get_app_documents_dir() / "hfh"


def get_zenodo_output_dir() -> Path:
    """Directorio por defecto donde 'zenodo prepare' prepara el registro para Zenodo."""
    return get_app_documents_dir() / "zenodo"


def get_b2share_output_dir() -> Path:
    """Directorio por defecto donde 'b2share prepare' prepara el registro para B2SHARE."""
    return get_app_documents_dir() / "b2share"


def get_gbif_output_dir() -> Path:
    """Directorio por defecto donde 'gbif register' lee/escribe gbif_linked_dataset_record.json."""
    return get_app_documents_dir() / "gbif"


def get_software_output_dir() -> Path:
    """Directorio por defecto donde se clonan los repositorios git de productos software."""
    return get_app_documents_dir() / "software"


def get_camtrapdp_archive_output_dir() -> Path:
    """Directorio por defecto donde se descargan/extraen los Camtrap DP obtenidos por URL pública."""
    return get_app_documents_dir() / "camtrapdp-archive"


def default_sessions_dir() -> Path:
    """Dónde persisten las sesiones si GENERAL.sessions_dir no dice otra cosa:
    <Documents>/wildintel-publisher/sessions."""
    return get_app_documents_dir() / "sessions"


def get_logs_dir() -> Path:
    """Dónde va el log de la aplicación — la carpeta de logs del sistema, que es
    estado: ~/.local/state/wildintel-publisher/log en Linux (ver logging_setup).
    No es configurable."""
    return Path(platformdirs.user_log_dir(APP_NAME))


def legacy_logs_dir() -> Path:
    """Dónde se guardaban los logs antes: junto a settings.toml."""
    return DEFAULT_SETTINGS_DIR / "logs"


def default_reports_dir() -> Path:
    """Dónde se guardan los informes (reports) si GENERAL.reports_dir no dice otra cosa:
    <Documents>/wildintel-publisher/reports."""
    return get_app_documents_dir() / "reports"
