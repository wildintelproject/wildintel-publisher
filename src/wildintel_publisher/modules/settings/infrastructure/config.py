"""Configuración de la aplicación — cargada con Dynaconf y validada con Pydantic.

El fichero de configuración vive en el directorio de app del usuario (no en
el repo), porque las credenciales de Trapper son específicas de cada
máquina/usuario:
  - Linux:   ~/.config/wildintel-publisher/settings.toml
  - macOS:   ~/Library/Application Support/wildintel-publisher/settings.toml
  - Windows: %APPDATA%\\wildintel-publisher\\settings.toml
Se genera automáticamente con los valores por defecto la primera vez que se usa.
"""
import re
import sys
import uuid
from pathlib import Path
from typing import Any, Literal, Optional

import platformdirs
import typer
from dynaconf import Dynaconf, loaders
from pydantic import BaseModel, Field, field_validator, model_validator

APP_NAME = "wildintel-publisher"

# Cuando se ejecuta como un ejecutable PyInstaller (--onefile), __file__ vive
# dentro del directorio temporal de extracción, no junto a templates/ como en
# checkout normal — sys._MEIPASS es la raíz de ese bundle (ver
# --add-data "templates:templates" en el workflow de release).
if getattr(sys, "frozen", False):
    REPO_ROOT = Path(sys._MEIPASS)  # type: ignore[attr-defined]
else:
    # src/wildintel_publisher/modules/settings/infrastructure/config.py → the repository's root (templates/).
    REPO_ROOT = Path(__file__).resolve().parents[5]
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


def get_sessions_dir(settings: Optional["Settings"] = None) -> Path:
    """Directorio donde persisten las sesiones de publicación en curso o
    interrumpidas — ver services.publish_orchestrator (web app):
    GENERAL.sessions_dir si está, si no default_sessions_dir()."""
    settings = settings or load_settings()
    custom = settings.GENERAL.sessions_dir
    return Path(custom).expanduser() if custom else default_sessions_dir()


def _slug_to_dataset_name(slug: str) -> str:
    """Deriva un nombre legible ('wildintel-camtrapdp' -> 'Wildintel Camtrapdp')
    a partir de un slug, igual que donadataset.config._slug_to_dataset_name."""
    return slug.replace("-", " ").replace("_", " ").title()


LogLevel = Literal["ERROR", "WARNING", "INFO", "DEBUG"]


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


class GeneralSettings(BaseModel):
    log_level: LogLevel = Field(
        default="INFO",
        description="How much the app logs, to the console and its log file. (GENERAL.log_level)",
    )
    # None until the user picks one — resolved against default_reports_dir() so moving the
    # app's documents dir (a platformdirs choice) doesn't strand an old absolute path baked
    # into settings.toml.
    reports_dir: Optional[str] = Field(
        default=None,
        description="A folder of its own for the reports of the validations and publications, instead of the \"reports\" folder inside the app's documents folder. (GENERAL.reports_dir)",
    )

    sessions_dir: Optional[str] = Field(
        default=None,
        description="A folder of its own for the sessions — what a publication in progress or interrupted keeps while it runs — instead of the \"sessions\" folder inside the app's documents folder. (GENERAL.sessions_dir)",
    )

    show_welcome: bool = Field(
        default=True,
        description="Whether the welcome page is shown when the app opens: off, the app opens straight on the publishing wizard. (GENERAL.show_welcome)",
    )

    @field_validator("reports_dir", "sessions_dir")
    @classmethod
    def _absolute(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not value.strip():
            return None
        if not Path(value.strip()).expanduser().is_absolute():
            raise ValueError("must be an absolute path (or start with ~)")
        return value.strip()


class TrapperSettings(BaseModel):
    """Valores por defecto reutilizados entre ejecuciones de 'prepare'.

    Igual que GBIFSettings en donadataset (Basic Auth con user_name/user_password):
    las variables de entorno WILDINTEL_BASE_URL/WILDINTEL_USER_NAME/
    WILDINTEL_USER_PASSWORD, si están definidas, tienen prioridad sobre estos
    valores — ver commands/camtrapdp.py, donde son el envvar= de cada flag.

    Los valores por defecto del propio Camtrap DP (título, descripción,
    licencia) viven en CamtrapDPSettings."""
    base_url: Optional[str] = Field(
        default=None,
        description=(
            "Base URL of the Trapper instance, e.g. https://trapper.miteco.es. The "
            "WILDINTEL_BASE_URL environment variable, if set, takes priority over this "
            "value. (TRAPPER.base_url)"
        ),
    )
    user_name: Optional[str] = Field(
        default=None,
        description=(
            "Trapper user with access to the classification project. The "
            "WILDINTEL_USER_NAME environment variable, if set, takes priority over this "
            "value. (TRAPPER.user_name)"
        ),
    )
    user_password: Optional[str] = Field(
        default=None,
        description=(
            "Password of the Trapper user. The WILDINTEL_USER_PASSWORD environment "
            "variable, if set, takes priority over this value. (TRAPPER.user_password)"
        ),
        json_schema_extra={"secret": True},
    )
    project_id: Optional[int] = Field(
        default=None,
        description=(
            "Default id of the Trapper classification project to fetch the Camtrap DP "
            "from — can be overridden with --project-id. (TRAPPER.project_id)"
        ),
    )
    download_workers: int = Field(
        default=4, ge=1, le=32,
        description=(
            "How many images are downloaded at once when a dataset's images are fetched (mirror "
            "mode, S3 upload) — 1 downloads them one by one. (TRAPPER.download_workers)"
        ),
    )
    retry_attempts: int = Field(
        default=3,
        description=(
            "How many times a Trapper network call (test connection, generate/download the Camtrap DP "
            "package) is attempted in total before giving up — 1 means no retry. (TRAPPER.retry_attempts)"
        ),
    )
    retry_wait_seconds: float = Field(
        default=2.0,
        description=(
            "Base wait, in seconds, between retries of a failed Trapper network call — grows "
            "exponentially (2x) on each further attempt. (TRAPPER.retry_wait_seconds)"
        ),
    )



class CamtrapDPSettings(BaseModel):
    """Valores por defecto de cualquier Camtrap DP, venga de Trapper, de un
    directorio local o de una URL pública.

    dataset_slug/dataset_name/description son la "semilla" que 'trapper
    download' pasa a Trapper (--title/--description) para que datapackage.json
    nazca ya con esos valores — 'hfh prepare' los lee de datapackage.json y NO
    tiene su propio fallback: si el camtrapdp no los trae, falla en vez de
    sustituirlos en silencio (ver services/hfh.py). license_* parchea la
    licencia "private" de cualquier Camtrap DP (ver
    camtrapdp_source._fix_license_from_trapper_settings)."""
    # WildINTEL project policy: every dataset is published under CC-BY-NC-4.0
    # (Attribution-NonCommercial), never plain CC-BY — deliberately fixed,
    # not something to vary per project/dataset. Used to patch any scope
    # (data/media) Trapper has left as "private" in datapackage.json (known
    # bug in Trapper's web license selector) — see
    # camtrapdp_source._fix_license_from_trapper_settings/
    # trapper.fetch_camtrapdp_package, applied regardless of which of the
    # three Camtrap DP sources (Trapper, Local Directory, Public URL) the
    # package came in through.
    license_id: Optional[str] = Field(
        default="CC-BY-NC-4.0",
        description=(
            "License identifier, e.g. CC-BY-NC-4.0 — used by 'trapper download' to patch "
            "any scope (data/media) that Trapper has left as \"private\" in "
            "datapackage.json (known bug in Trapper's web license selector). "
            "(CAMTRAPDP.license_id)"
        ),
    )
    license_name: Optional[str] = Field(
        default="Creative Commons Attribution-NonCommercial 4.0 International",
        description="Full license name, for the same patch. (CAMTRAPDP.license_name)",
    )
    license_url: Optional[str] = Field(
        default="https://creativecommons.org/licenses/by-nc/4.0/",
        description="License URL, for the same patch. (CAMTRAPDP.license_url)",
    )
    dataset_slug: Optional[str] = Field(
        default="wildintel-camtrapdp",
        description=(
            "Short internal identifier (lowercase, no spaces) used to derive dataset_name "
            "if not set by hand — unrelated to the HuggingFace Hub repo, that's "
            "HFH.repo_id. (CAMTRAPDP.dataset_slug)"
        ),
    )
    dataset_name: Optional[str] = Field(
        default=None,
        description=(
            "Default value of --title in 'trapper download' (title written into "
            "datapackage.json). If not set, it's derived automatically from dataset_slug. "
            "(CAMTRAPDP.dataset_name)"
        ),
    )
    description: Optional[str] = Field(
        default=None,
        description=(
            "Default value of --description in 'trapper download'. Left unset by default — "
            "CamtrapDPAdapter.extract_metadata always appends its own WildINTEL attribution "
            "paragraph to whatever description ends up in datapackage.json, regardless of this "
            "setting. (CAMTRAPDP.description)"
        ),
    )

    @model_validator(mode="after")
    def _derive_dataset_name(self) -> "CamtrapDPSettings":
        if not self.dataset_name and self.dataset_slug:
            self.dataset_name = _slug_to_dataset_name(self.dataset_slug)
        return self


class HFHSettings(BaseModel):
    """Valores por defecto reutilizados entre ejecuciones de 'hfh upload'/'hfh
    release' — solo lo que de verdad no puede salir del propio camtrapdp
    (message/repository_code no existen en el estándar Camtrap DP; repo_id/
    token son específicos de HuggingFace Hub). El resto (título, descripción,
    licencia, autores) se lee siempre de datapackage.json — si no está,
    'hfh prepare' falla en vez de sustituirlo por un valor de configuración."""
    message: Optional[str] = Field(
        default="If you use this dataset, please cite it as below.",
        description="Citation message in CITATION.cff. (HFH.message)",
    )
    repository_code: Optional[str] = Field(
        default="https://github.com/wildintelproject/wildintel-publisher",
        description="Source code repository URL. (HFH.repository_code)",
    )
    repo_id: Optional[str] = Field(
        default=None,
        description="HuggingFace Hub repository, format user_or_org/dataset. (HFH.repo_id)",
    )
    username: Optional[str] = Field(
        default=None,
        description=(
            "HuggingFace Hub username or organization name (just the part before '/' in "
            "repo_id) — unlike repo_id, this is worth remembering across different products, "
            "since the dataset name itself changes per product. (HFH.username)"
        ),
    )
    token: Optional[str] = Field(
        default=None,
        description=(
            "HuggingFace Hub access token (write permission) — "
            "https://huggingface.co/settings/tokens. The HF_TOKEN environment variable, "
            "if set, takes priority over this value. (HFH.token)"
        ),
        json_schema_extra={"secret": True},
    )


class ZenodoSettings(BaseModel):
    """Valores por defecto reutilizados entre ejecuciones de 'zenodo upload'/
    'zenodo release'/'zenodo sync-doi'. Igual que HFHSettings: título,
    descripción, licencia y autores salen siempre de datapackage.json — solo
    lo que Zenodo necesita y no existe en el estándar Camtrap DP vive aquí."""
    environment: Optional[Literal["sandbox", "production"]] = Field(
        default="sandbox",
        description=(
            "Zenodo environment: 'sandbox' (sandbox.zenodo.org, testing, no real DOI) or "
            "'production' (zenodo.org, real DOI). (ZENODO.environment)"
        ),
    )
    sandbox_communities: Optional[str] = Field(
        default=None,
        description=(
            "Zenodo Sandbox communities to submit the deposition to when creating it, comma-"
            "separated (communities are per environment). (ZENODO.sandbox_communities)"
        ),
    )
    production_communities: Optional[str] = Field(
        default=None,
        description=(
            "Zenodo communities to submit the deposition to when creating it, comma-"
            "separated (e.g. wildintelproject). (ZENODO.production_communities)"
        ),
    )
    sandbox_token: Optional[str] = Field(
        default=None,
        description=(
            "Zenodo Sandbox access token (sandbox.zenodo.org — a separate account from "
            "production's) — https://sandbox.zenodo.org/account/settings/applications/tokens/new/. "
            "Used when environment=sandbox. The ZENODO_TOKEN environment variable, if set, "
            "takes priority over this value. (ZENODO.sandbox_token)"
        ),
        json_schema_extra={"secret": True},
    )
    production_token: Optional[str] = Field(
        default=None,
        description=(
            "Zenodo access token (zenodo.org) — "
            "https://zenodo.org/account/settings/applications/tokens/new/. Used when "
            "environment=production. The ZENODO_TOKEN environment variable, if set, takes "
            "priority over this value. (ZENODO.production_token)"
        ),
        json_schema_extra={"secret": True},
    )

    max_record_size_gb: Optional[float] = Field(
        default=50, gt=0,
        description=(
            "Most a whole Zenodo record may weigh (all its files together), in GB. Checked when the record is prepared, so a dataset that is too big fails before anything is uploaded. Empty means no limit. (ZENODO.max_record_size_gb)"
        ),
    )
    max_files: Optional[int] = Field(
        default=100, ge=1,
        description=(
            "Most files a Zenodo record may hold. Checked when the record is prepared. Empty means no limit. (ZENODO.max_files)"
        ),
    )
    max_file_size_gb: Optional[float] = Field(
        default=None, gt=0,
        description=(
            "Most a single file of a Zenodo record may weigh, in GB — also the size an archive of images is resized to fit. Empty means no limit beyond the record's own. (ZENODO.max_file_size_gb)"
        ),
    )

    def value_for(self, field: str, environment: Optional[str] = None) -> Optional[str]:
        """The saved value of a per-environment `field` (sandbox_<field> /
        production_<field>) for `environment` (default: the configured one)."""
        return getattr(self, f"{environment or self.environment}_{field}")


class B2ShareSettings(BaseModel):
    """Valores por defecto reutilizados entre ejecuciones de 'b2share upload'/
    'b2share release'/'b2share sync-pid'. Igual que ZenodoSettings: título,
    descripción, licencia y autores salen siempre de datapackage.json — solo
    lo que B2SHARE necesita y no existe en el estándar Camtrap DP vive aquí.
    A diferencia de Zenodo/HFH, B2SHARE no da PID/DOI hasta que un moderador
    de la comunidad EUDAT aprueba el registro — puede quedar pendiente tras
    'b2share release'."""
    environment: Optional[Literal["sandbox", "production"]] = Field(
        default="sandbox",
        description=(
            "B2SHARE environment: 'sandbox' (trng-b2share.eudat.eu, testing) or "
            "'production' (b2share.eudat.eu, real PID/DOI). (B2SHARE.environment)"
        ),
    )
    sandbox_community_id: Optional[str] = Field(
        default=None,
        description=(
            "UUID of the EUDAT B2SHARE community this record belongs to on the sandbox "
            "(trng-b2share.eudat.eu) — a different UUID from production's. Request it from "
            "EUDAT (it cannot be guessed). (B2SHARE.sandbox_community_id)"
        ),
    )
    production_community_id: Optional[str] = Field(
        default=None,
        description=(
            "UUID of the EUDAT B2SHARE community this record belongs to on production "
            "(b2share.eudat.eu). Request it from EUDAT (it cannot be guessed). "
            "(B2SHARE.production_community_id)"
        ),
    )
    sandbox_token: Optional[str] = Field(
        default=None,
        description=(
            "B2SHARE sandbox access token (trng-b2share.eudat.eu — a separate account from "
            "production's), generated from your profile there. Used when environment=sandbox. "
            "The B2SHARE_TOKEN environment variable, if set, takes priority over this value. "
            "(B2SHARE.sandbox_token)"
        ),
        json_schema_extra={"secret": True},
    )
    production_token: Optional[str] = Field(
        default=None,
        description=(
            "B2SHARE access token (b2share.eudat.eu), generated from your profile there. "
            "Used when environment=production. The B2SHARE_TOKEN environment variable, if "
            "set, takes priority over this value. (B2SHARE.production_token)"
        ),
        json_schema_extra={"secret": True},
    )

    max_record_size_gb: Optional[float] = Field(
        default=None, gt=0,
        description=(
            "Most a whole B2SHARE record may weigh (all its files together), in GB. Checked when the record is prepared, so a dataset that is too big fails before anything is uploaded. Empty means no limit. (B2SHARE.max_record_size_gb)"
        ),
    )
    max_files: Optional[int] = Field(
        default=100, ge=1,
        description=(
            "Most files a B2SHARE record may hold. Checked when the record is prepared. Empty means no limit. (B2SHARE.max_files)"
        ),
    )
    max_file_size_gb: Optional[float] = Field(
        default=20, gt=0,
        description=(
            "Most a single file of a B2SHARE record may weigh, in GB — also the size an archive of images is resized to fit. Empty means no limit beyond the record's own. (B2SHARE.max_file_size_gb)"
        ),
    )

    def value_for(self, field: str, environment: Optional[str] = None) -> Optional[str]:
        """The saved value of a per-environment `field` (sandbox_<field> /
        production_<field>) for `environment` (default: the configured one)."""
        return getattr(self, f"{environment or self.environment}_{field}")


class GBIFInstallation(BaseModel):
    """Una instalación GBIF ya registrada y seleccionable — a diferencia de
    PRODUCT.organizations (una organización real-world, compartida con el
    editor de publisher/rightsHolder del wizard), una instalación es un
    concepto exclusivo de GBIF (el sistema/software que sirve los datos —
    en este caso, esta misma app actuando de fuente) sin ningún equivalente
    en los productos, así que vive aquí, no ahí. sandbox/production son
    Registries independientes con su propio UUID cada uno para la MISMA
    instalación real — nunca se derivan el uno del otro."""
    title: str = Field(description="Nombre legible de la instalación, solo para el desplegable del wizard.")
    sandbox_installation_key: Optional[str] = Field(
        default=None, description="UUID de esta instalación en el Registry sandbox de GBIF (gbif-test.org).",
    )
    production_installation_key: Optional[str] = Field(
        default=None, description="UUID de esta instalación en el Registry de producción de GBIF (gbif.org).",
    )


class GBIFSettings(BaseModel):
    """Valores por defecto reutilizados entre ejecuciones de 'gbif register'.
    A diferencia de HFH/Zenodo/B2SHARE, GBIF no aloja ningún fichero: solo
    registra en su Registry un dataset que apunta a una URL donde el
    camtrapdp YA está publicado (HuggingFace Hub, Zenodo, B2SHARE, o
    cualquier otro sitio público) — por eso no hay aquí ni token de subida
    ni modo self-contained/hfh-repo-id. Título/descripción/licencia salen,
    igual que en los demás, de metadata.json (ver services.product) — solo
    lo que la Registry API de GBIF exige y no existe en el estándar Camtrap
    DP vive aquí. publishing_organization_key/installation_key no se pueden
    adivinar: hacen falta una organización e instalación ya registradas y
    endosadas a mano en gbif.org (o su sandbox, gbif-test.org) — ver el
    mensaje que imprime 'gbif register' si faltan. La Registry API usa
    Basic Auth (username/password de tu cuenta gbif.org), no un token único
    como Zenodo/B2SHARE."""
    environment: Optional[Literal["sandbox", "production"]] = Field(
        default="sandbox",
        description=(
            "GBIF Registry API environment: 'sandbox' (gbif-test.org, testing, requires "
            "its own separate account/organization) or 'production' (gbif.org, real "
            "public dataset). (GBIF.environment)"
        ),
    )
    sandbox_publishing_organization_key: Optional[str] = Field(
        default=None,
        description=(
            "UUID of your organization already registered and endorsed on gbif-test.org. "
            "Cannot be guessed. (GBIF.sandbox_publishing_organization_key)"
        ),
    )
    production_publishing_organization_key: Optional[str] = Field(
        default=None,
        description=(
            "UUID of your organization already registered and endorsed on gbif.org. "
            "Cannot be guessed. (GBIF.production_publishing_organization_key)"
        ),
    )
    sandbox_installation_key: Optional[str] = Field(
        default=None,
        description=(
            "UUID of your installation already registered under that organization on "
            "gbif-test.org. Cannot be guessed. (GBIF.sandbox_installation_key)"
        ),
    )
    production_installation_key: Optional[str] = Field(
        default=None,
        description=(
            "UUID of your installation already registered under that organization on "
            "gbif.org. Cannot be guessed. (GBIF.production_installation_key)"
        ),
    )
    registry_language: Optional[str] = Field(
        default="eng",
        description=(
            "Language code (ISO 639-2/T, e.g. eng/spa) required by the Registry API's "
            "'language' field when registering the dataset. (GBIF.registry_language)"
        ),
    )
    sandbox_username: Optional[str] = Field(
        default=None,
        description=(
            "Username of your gbif-test.org account (a separate account from production's) "
            "— the Registry API uses Basic Auth. Used when environment=sandbox. The "
            "GBIF_USERNAME environment variable, if set, takes priority over this value. "
            "(GBIF.sandbox_username)"
        ),
        json_schema_extra={"secret": True},
    )
    sandbox_password: Optional[str] = Field(
        default=None,
        description=(
            "Password of that same gbif-test.org account. The GBIF_PASSWORD environment "
            "variable, if set, takes priority over this value. (GBIF.sandbox_password)"
        ),
        json_schema_extra={"secret": True},
    )
    production_username: Optional[str] = Field(
        default=None,
        description=(
            "Username of your gbif.org account — the Registry API uses Basic Auth. Used "
            "when environment=production. The GBIF_USERNAME environment variable, if set, "
            "takes priority over this value. (GBIF.production_username)"
        ),
        json_schema_extra={"secret": True},
    )
    production_password: Optional[str] = Field(
        default=None,
        description=(
            "Password of that same gbif.org account. The GBIF_PASSWORD environment variable, "
            "if set, takes priority over this value. (GBIF.production_password)"
        ),
        json_schema_extra={"secret": True},
    )

    def value_for(self, field: str, environment: Optional[str] = None) -> Optional[str]:
        """The saved value of a per-environment `field` (sandbox_<field> /
        production_<field>) for `environment` (default: the configured one)."""
        return getattr(self, f"{environment or self.environment}_{field}")

    installations: list[GBIFInstallation] = Field(
        default_factory=lambda: [
            GBIFInstallation(title="WildINTEL", sandbox_installation_key="9970e64a-f762-11e1-a439-00145eb45e9a"),
        ],
        description=(
            "Selectable installations for the web wizard's own \"Installation UUID\" "
            "dropdown (see GBIFPublishForm.tsx). (GBIF.installations)"
        ),
    )


class S3Remote(BaseModel):
    """Un remoto S3-compatible con nombre — las conexiones guardadas entre las que
    elige el paso opcional del wizard (ver S3Settings.remotes). Cada remoto es un
    repositorio S3-compatible (AWS S3, MinIO, cualquier otro que hable el
    mismo API) — el paso opcional del wizard "¿Subir las imágenes a un
    repositorio público?" (ver services.s3_service). Independiente de a qué
    repositorio(s) de metadatos se publique después (HFH/Zenodo/B2SHARE/
    GBIF): al terminar la subida, media.csv's filePath queda apuntando a la
    URL pública de cada imagen en el bucket, así que cada repo posterior la
    trata como ya-públicamente-alojada (modo Link) igual que si HFH la
    hubiera alojado (ver common.rewrite_media_filepaths_to_hfh)."""
    id: str = Field(
        default_factory=lambda: uuid.uuid4().hex[:8],
        description="Stable identifier the web app refers to this remote by — survives renaming it. (S3.remotes.id)",
    )
    name: str = Field(
        default="WildINTEL",
        description="Name this remote is listed under on the settings page and in the wizard. (S3.remotes.name)",
    )
    endpoint_url: Optional[str] = Field(
        default="https://s3.wildintel.uhu.es:9443",
        description=(
            "S3-compatible endpoint URL (leave empty for AWS S3 itself, e.g. "
            "https://s3.eu-west-1.amazonaws.com; set for MinIO or any other "
            "self-hosted/alternative provider). (S3.remotes.endpoint_url)"
        ),
    )
    region: Optional[str] = Field(
        default="garage",
        description="S3 region (e.g. eu-west-1) — required by AWS S3, optional for most other providers. (S3.remotes.region)",
    )
    bucket: Optional[str] = Field(
        default="public",
        description="Bucket the images are uploaded to. Cannot be guessed — must already exist and be public-readable. (S3.remotes.bucket)",
    )
    prefix: Optional[str] = Field(
        default=None,
        description="Key prefix every uploaded image is stored under inside the bucket (e.g. wildintel/images) — optional. (S3.remotes.prefix)",
    )
    public_base_url: Optional[str] = Field(
        default="https://media.wildintel.uhu.es",
        description=(
            "Base URL images are publicly reachable at once uploaded (e.g. a CDN/custom domain fronting the "
            "bucket) — each file's own public URL is this plus its key. Left unset (the default), the "
            "endpoint's own path-style URL is used instead ({endpoint_url}/{bucket}/{key}), or "
            "https://{bucket}.s3.{region}.amazonaws.com/{key} for AWS S3 itself (no endpoint_url). (S3.remotes.public_base_url)"
        ),
    )
    access_key: Optional[str] = Field(
        default=None,
        description=(
            "Access key ID for the bucket above. The S3_ACCESS_KEY environment variable is used "
            "when this is empty. (S3.remotes.access_key)"
        ),
        json_schema_extra={"secret": True},
    )
    secret_key: Optional[str] = Field(
        default=None,
        description=(
            "Secret access key matching access_key above. The S3_SECRET_KEY environment variable is used "
            "when this is empty. (S3.remotes.secret_key)"
        ),
        json_schema_extra={"secret": True},
    )
    verify_ssl: bool = Field(
        default=True,
        description=(
            "Whether to validate the endpoint's TLS certificate. Turn off ONLY for a trusted endpoint with a "
            "self-signed certificate (e.g. a self-hosted MinIO/Garage) — it disables protection against "
            "man-in-the-middle attacks. (S3.remotes.verify_ssl)"
        ),
    )

class S3Settings(BaseModel):
    """The "S3 image hosting" section: the saved remotes the wizard can upload
    a package's public images to, and how its network calls are retried."""
    remotes: list[S3Remote] = Field(
        default_factory=lambda: [S3Remote()],
        description="Saved S3-compatible remotes the wizard's image upload step chooses between. (S3.remotes)",
    )
    retry_attempts: int = Field(
        default=3,
        description=(
            "How many times a network call of the image download/upload step (see services.s3_service) is "
            "attempted in total before giving up — 1 means no retry. (S3.retry_attempts)"
        ),
    )
    retry_wait_seconds: float = Field(
        default=2.0,
        description=(
            "Base wait, in seconds, between retries of a failed download/upload call — grows "
            "exponentially (2x) on each further attempt. (S3.retry_wait_seconds)"
        ),
    )


class Organization(BaseModel):
    """One selectable entry of PRODUCT.organizations below — the web
    wizard's metadata-editing step (WizardPage.tsx) offers these as the
    options for BOTH the product's "publisher" and its rights holder
    (Camtrap DP: datapackage.json's "publisher"/"rightsHolder" contributor
    roles; YOLO: data.yaml's "publisher"/"copyright_holders"), so one shared
    list covers both instead of two. Also offered, separately, as the
    "Publishing organization UUID" dropdown in GBIFPublishForm.tsx — see
    gbif_sandbox_organization_key/gbif_production_organization_key below."""
    title: str = Field(description="Organization name, written as-is as the publisher/rights holder's own name.")
    path: Optional[str] = Field(default=None, description="Organization website, written as the publisher's own website.")
    email: Optional[str] = Field(
        default=None,
        description=(
            "Contact email, written into the contributor's own \"email\" — only meaningful "
            "for the publisher role (see services.common.resolve_publisher); rightsHolder "
            "ignores it."
        ),
    )
    gbif_sandbox_organization_key: Optional[str] = Field(
        default=None,
        description=(
            "This organization's own UUID on GBIF's sandbox Registry (gbif-test.org) — a "
            "SEPARATE registration from production's own, with its own UUID (GBIF's sandbox "
            "and production are independent systems). Left unset (the default) if this "
            "organization has no sandbox registration to offer as a quick-fill option."
        ),
    )
    gbif_production_organization_key: Optional[str] = Field(
        default=None,
        description=(
            "This organization's own UUID on GBIF's production Registry (gbif.org) — see "
            "gbif_sandbox_organization_key above for why it's a distinct value, never derived "
            "from it."
        ),
    )


class Author(BaseModel):
    """One selectable entry of PRODUCT.authors below — the web wizard's
    metadata-editing step offers these as quick-add options for a product's
    authors (same {name, affiliation} shape as metadata.json's own authors).
    An author is always editable in the wizard after adding it."""
    name: str = Field(description="Author's full name, written as-is as the author's own name.")
    affiliation: Optional[str] = Field(
        default=None,
        description="Author's affiliation(s), free text — several are joined with '; '.",
    )


_IOP_PAS = (
    "Institute of Nature Conservation, Polish Academy of Sciences, al. Adama Mickiewicza 33, "
    "31-120 Kraków, Poland"
)
_IDIV = "German Centre for Integrative Biodiversity Research (iDiv) Halle-Jena-Leipzig, Leipzig, Germany"
_USN = "Department of Natural Sciences and Environmental Health, University of South-Eastern Norway, Bø, Norway"
_GBIF_ES = "Spanish Node of the Global Biodiversity Information Facility (GBIF-Spain), Madrid, Spain"
_MIT_AID = "Faculty of Artificial Intelligence and Decision-Making, Massachusetts Institute of Technology, Cambridge, MA, USA"
_UHU_DEPARTMENT = "Department of Integrated Sciences, Faculty of Experimental Sciences, University of Huelva, Huelva, Spain"


class ProductSettings(BaseModel):
    """Settings shared by every product type. organizations: selectable as
    a product's own publisher/rights holder in the web wizard's
    metadata-editing step — hand-edit settings.toml's own
    [[PRODUCT.organizations]] array-of-tables to add/remove one, no
    frontend change needed. The same list also backs GBIFPublishForm's own
    "Publishing organization UUID" quick-fill dropdown (see each entry's
    own gbif_sandbox_organization_key/gbif_production_organization_key).
    The CLI's own 'trapper download'/'gbif register' never read this —
    neither has an equivalent organization-picking step of its own.

    Formerly CAMTRAPDP.organizations — see Settings's own migration."""
    organizations: list[Organization] = Field(
        default_factory=lambda: [
            Organization(
                title="Institute of Nature Conservation PAS", path="https://www.iop.krakow.pl/",
                gbif_sandbox_organization_key="f121e450-78ba-11d8-a19c-b8a03c50a862",
                gbif_production_organization_key="f121e450-78ba-11d8-a19c-b8a03c50a862",
            ),
            Organization(
                title="University of Huelva", path="https://www.uhu.es/",
                gbif_production_organization_key="37ec4ca1-fb42-4e11-939e-dafa4aa78e9e",
            ),
            Organization(
                title="University of South-Eastern Norway", path="https://www.usn.no/",
                gbif_production_organization_key="7f3b33d6-3864-4fd7-b6be-e4cbeba014b1",
            ),
            Organization(
                title="German Centre for Integrative Biodiversity Research", path="https://www.idiv.de/",
                gbif_sandbox_organization_key="b48dbd22-0452-4c31-a6b5-28f04e99d8cf",
                gbif_production_organization_key="b48dbd22-0452-4c31-a6b5-28f04e99d8cf",
            ),
            Organization(title="Spanish National Research Council", path="https://www.csic.es/"),
            Organization(title="Massachusetts Institute of Technology", path="https://www.mit.edu/"),
            Organization(title="Spanish Node of the Global Biodiversity Information Facility", path="https://www.gbif.es/"),
        ],
        description="Selectable publisher/rights holder organizations for the web wizard's metadata-editing step. (PRODUCT.organizations)",
    )
    authors: list[Author] = Field(
        default_factory=lambda: [
            Author(
                name="Javier Calzada Samperio",
                affiliation=(
                    "Departamento de Ciencias Integradas y Centro de Estudios Avanzados en Física, Matemáticas y "
                    "Computación, Facultad de Ciencias Experimentales, Universidad de Huelva, Huelva, 21071, Spain"
                ),
            ),
            Author(name="Santiago Gutiérrez-Zapata", affiliation=_UHU_DEPARTMENT),
            Author(
                name="Simone Santoro",
                affiliation=(
                    f"{_UHU_DEPARTMENT}; Department of Natural Sciences and Environmental Health, "
                    "University of South-Eastern Norway, Bø, Norway"
                ),
            ),
            Author(
                name="Manuel E. Gegundez-Arias",
                affiliation=f"{_UHU_DEPARTMENT}; Science and Technology Research Centre, Universidad de Huelva, Huelva, Spain",
            ),
            Author(
                name="Iñaki Fernández de Viana",
                affiliation="Department Information Technologies, University of Huelva, 21007 Huelva, Spain",
            ),
            Author(name="Lenka Straková", affiliation=_UHU_DEPARTMENT),
            Author(name="Agata Kaczówka", affiliation=_IOP_PAS),
            Author(name="Nuria Selva", affiliation=_IOP_PAS),
            Author(name="Tomasz Zwijacz-Kozica", affiliation=_IOP_PAS),
            Author(name="Carlos Bautista", affiliation=_IOP_PAS),
            Author(name="Weronika Czop", affiliation=_IOP_PAS),
            Author(name="Iwona Huber-Dąbrowska", affiliation=_IOP_PAS),
            Author(name="Seth Wong", affiliation=_IOP_PAS),
            Author(name="Néstor Fernández", affiliation=_IDIV),
            Author(name="Pedro Mittelman", affiliation=_IDIV),
            Author(name="Andreas Zedrosser", affiliation=_USN),
            Author(name="Pradeep Joshi", affiliation=_USN),
            Author(name="Francisco Pando", affiliation=_GBIF_ES),
            Author(name="Katia Cezón", affiliation=_GBIF_ES),
            Author(name="Sara Beery", affiliation=_MIT_AID),
        ],
        description="Selectable authors the web wizard's metadata-editing step can add to a product. (PRODUCT.authors)",
    )


# Campos que antes vivían en TRAPPER y ahora en CAMTRAPDP (ver CamtrapDPSettings).
_MOVED_TO_CAMTRAPDP = (
    "dataset_slug", "dataset_name", "description", "license_id", "license_name", "license_url",
)


# Campos que antes vivían directamente en S3 y ahora en cada S3Remote.
_S3_REMOTE_FIELDS = (
    "endpoint_url", "region", "bucket", "prefix", "public_base_url", "access_key", "secret_key", "verify_ssl",
)


class Settings(BaseModel):
    GENERAL: GeneralSettings = Field(default_factory=GeneralSettings)
    TRAPPER: TrapperSettings = Field(default_factory=TrapperSettings)
    CAMTRAPDP: CamtrapDPSettings = Field(default_factory=CamtrapDPSettings)
    HFH: HFHSettings = Field(default_factory=HFHSettings)
    ZENODO: ZenodoSettings = Field(default_factory=ZenodoSettings)
    B2SHARE: B2ShareSettings = Field(default_factory=B2ShareSettings)
    GBIF: GBIFSettings = Field(default_factory=GBIFSettings)
    S3: S3Settings = Field(default_factory=S3Settings)
    PRODUCT: ProductSettings = Field(default_factory=ProductSettings)

    @model_validator(mode="before")
    @classmethod
    def _migrate_legacy_layout(cls, data: Any) -> Any:
        """A settings.toml written by an older version:
        - organizations used to live under [[CAMTRAPDP.organizations]], before
          they became shared by every product type — read from there
          (keeping any hand-edits) unless PRODUCT already has its own;
        - dataset_slug/dataset_name/description/license_* used to live under
          [TRAPPER], before they got their own [CAMTRAPDP] section — moved
          over unless CAMTRAPDP already sets them."""
        if not isinstance(data, dict):
            return data
        data = dict(data)
        camtrapdp = dict(data.get("CAMTRAPDP") or {})
        if "organizations" in camtrapdp:
            legacy_organizations = camtrapdp.pop("organizations")
            if "PRODUCT" not in data:
                data["PRODUCT"] = {"organizations": legacy_organizations}
        trapper = data.get("TRAPPER")
        if isinstance(trapper, dict) and any(field in trapper for field in _MOVED_TO_CAMTRAPDP):
            trapper = dict(trapper)
            for field in _MOVED_TO_CAMTRAPDP:
                if field in trapper:
                    camtrapdp.setdefault(field, trapper.pop(field))
            data["TRAPPER"] = trapper
        if camtrapdp or "CAMTRAPDP" in data:
            data["CAMTRAPDP"] = camtrapdp
        # These fields used to be one single value, whichever environment was selected — it becomes the one of
        # that environment (GBIF.environment's own default, sandbox, included).
        for section, legacy_fields in (
            ("ZENODO", ("token", "communities")),
            ("B2SHARE", ("token", "community_id")),
            ("GBIF", ("username", "password", "publishing_organization_key", "installation_key")),
        ):
            block = data.get(section)
            if isinstance(block, dict) and any(f in block for f in legacy_fields):
                block = dict(block)
                environment = block.get("environment") or "sandbox"
                for f in legacy_fields:
                    if f in block:
                        block.setdefault(f"{environment}_{f}", block.pop(f))
                data[section] = block
        s3 = data.get("S3")
        if isinstance(s3, dict) and "remotes" not in s3 and any(f in s3 for f in _S3_REMOTE_FIELDS):
            # The S3 section used to hold one single connection — it becomes
            # the first of the saved remotes.
            s3 = dict(s3)
            legacy = {f: s3.pop(f) for f in _S3_REMOTE_FIELDS if f in s3}
            s3["remotes"] = [{"id": "default", "name": "Default", **legacy}]
            data["S3"] = s3
        return data


class ConfigInfo(BaseModel):
    """One settings file the user can switch to — see list_configs."""
    id: str
    name: str
    path: str
    active: bool


def _config_path(config_id: str) -> Path:
    return DEFAULT_CONFIG_FILE if config_id == DEFAULT_CONFIG_ID else CONFIGS_DIR / f"{config_id}.toml"


def _config_ids() -> list[str]:
    extra = sorted(p.stem for p in CONFIGS_DIR.glob("*.toml")) if CONFIGS_DIR.is_dir() else []
    return [DEFAULT_CONFIG_ID, *(config_id for config_id in extra if config_id != DEFAULT_CONFIG_ID)]


def active_config_id() -> str:
    """The id of the config in use: the one ACTIVE_CONFIG_POINTER names, or
    the default one if it's missing, empty or names a file that's gone."""
    try:
        config_id = ACTIVE_CONFIG_POINTER.read_text(encoding="utf-8").strip()
    except OSError:
        return DEFAULT_CONFIG_ID
    return config_id if config_id in _config_ids() else DEFAULT_CONFIG_ID


def active_config_file() -> Path:
    """The settings file every load_settings()/save_settings() call without
    an explicit file works on."""
    return _config_path(active_config_id())


def list_configs() -> list[ConfigInfo]:
    active = active_config_id()
    return [
        ConfigInfo(
            id=config_id, name="Default config" if config_id == DEFAULT_CONFIG_ID else config_id,
            path=str(_config_path(config_id)), active=config_id == active,
        )
        for config_id in _config_ids()
    ]


def create_config(name: str) -> str:
    """Writes a new config file with the default values — named after `name`
    (made file-name safe, and unique among the existing ones) — and returns
    its id. It doesn't become the active one.

    Raises:
        ValueError: if `name` has no letters or digits to name a file after.
    """
    base = re.sub(r"[^a-z0-9]+", "-", name.strip().lower()).strip("-")
    if not base:
        raise ValueError("A config needs a name with at least one letter or digit.")
    existing = set(_config_ids())
    config_id, suffix = base, 2
    while config_id in existing:
        config_id, suffix = f"{base}-{suffix}", suffix + 1
    CONFIGS_DIR.mkdir(parents=True, exist_ok=True)
    loaders.toml_loader.write(str(_config_path(config_id)), Settings().model_dump(mode="json"), merge=False)
    return config_id


def set_active_config(config_id: str) -> None:
    """Raises:
        KeyError: if there's no config with that id.
    """
    if config_id not in _config_ids():
        raise KeyError(config_id)
    ACTIVE_CONFIG_POINTER.parent.mkdir(parents=True, exist_ok=True)
    ACTIVE_CONFIG_POINTER.write_text(config_id, encoding="utf-8")


def config_file_for(config_id: str) -> Path:
    """Raises:
        KeyError: if there's no config with that id.
    """
    if config_id not in _config_ids():
        raise KeyError(config_id)
    return _config_path(config_id)


def _ensure_config_file(config_file: Path) -> None:
    """Crea config_file con los valores por defecto si todavía no existe."""
    if config_file.exists():
        return
    config_file.parent.mkdir(parents=True, exist_ok=True)
    defaults = Settings().model_dump(mode="json")
    loaders.toml_loader.write(str(config_file), defaults, merge=False)


def load_settings(config_file: Optional[Path] = None) -> Settings:
    config_file = config_file or active_config_file()
    _ensure_config_file(config_file)
    dynaconf_settings = Dynaconf(settings_files=[str(config_file)], envvar_prefix="WILDINTEL_PUBLISHER")
    return Settings.model_validate(dynaconf_settings.to_dict())


def save_settings(new: Settings, config_file: Optional[Path] = None) -> None:
    """Sobrescribe config_file entero con new — ver el router de
    settings.toml (web app), que preserva los secretos que llegan en blanco
    antes de llamar a esto."""
    config_file = config_file or active_config_file()
    config_file.parent.mkdir(parents=True, exist_ok=True)
    loaders.toml_loader.write(str(config_file), new.model_dump(mode="json"), merge=False)


def reports_dir(settings: Optional[Settings] = None) -> Path:
    """Dónde se guardan los informes de las validaciones y publicaciones:
    GENERAL.reports_dir si está, si no <Documents>/wildintel-publisher/reports
    (ver modules.reports)."""
    settings = settings or load_settings()
    custom = settings.GENERAL.reports_dir
    return Path(custom).expanduser() if custom else default_reports_dir()


settings = load_settings()
