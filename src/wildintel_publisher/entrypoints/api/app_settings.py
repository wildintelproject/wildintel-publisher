"""FastAPI router — the app's own settings.toml (see
modules.settings), edited on the settings page. A secret field
(json_schema_extra={"secret": True} in its schema) never goes back to the
frontend as a value: the response replaces it with a has_<field> boolean,
and saving one left blank keeps what's already saved."""
from dataclasses import asdict

from dishka.integrations.fastapi import DishkaSyncRoute, FromDishka
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response

from wildintel_publisher.modules.settings.infrastructure.api_schemas import NewConfigRequest, ShowWelcomeRequest
from wildintel_publisher.modules.products.domain.ports import ProductMetadataService
from wildintel_publisher.shared import logging_setup
from wildintel_publisher.entrypoints.config import Settings, default_reports_dir, default_sessions_dir
from wildintel_publisher.modules.settings.domain.ports import SettingsService
from wildintel_publisher.modules.settings.infrastructure.api_schemas import (
    ConfigFileAnswer,
    DeletedLogAnswer,
    OpenedConfigFolderAnswer,
    SettingsAnswer,
    ShowWelcomeAnswer,
)

router = APIRouter(prefix="/api/settings", tags=["settings"], route_class=DishkaSyncRoute)
Service = FromDishka[SettingsService]


def _public(settings: Settings, service: SettingsService) -> dict:
    """The settings as the web app gets them: each secret replaced by whether it is saved.

    Args:
        settings: The settings.
        service: Says which fields are secret.

    Returns:
        Section by section, with ``has_<name>`` for each secret and a few read-only values in ``GENERAL``.
    """
    data = settings.model_dump(mode="json")
    for section, fields in service.secret_fields().items():
        # S3 keeps its secrets per saved remote, not in the section itself.
        records = data["S3"]["remotes"] if section == "S3.remotes" else [data[section]]
        for record in records:
            for field in fields:
                record[f"has_{field}"] = bool(record.pop(field))
    # Read-only: where the log goes, and whether the environment overrides
    # the level set here.
    data["GENERAL"]["log_file"] = str(logging_setup.log_file())
    data["GENERAL"]["log_level_override"] = logging_setup.env_override()
    data["GENERAL"]["config_file"] = str(service.active_config_file())
    data["GENERAL"]["default_reports_dir"] = str(default_reports_dir())
    data["GENERAL"]["default_sessions_dir"] = str(default_sessions_dir())
    return data


@router.get("", response_model=SettingsAnswer, response_model_exclude_unset=True)
def get_settings(service: Service) -> dict:
    """The settings, without their secrets.

    \f

    Args:
        service: The settings.

    Returns:
        See ``_public``.
    """
    return _public(service.load(), service)


@router.put("", response_model=SettingsAnswer, response_model_exclude_unset=True)
def update_settings(new: Settings, service: Service) -> dict:
    """Replaces every setting, except a secret left blank, which keeps the saved one (an S3 remote's, by its id).

    \f

    Args:
        new: The settings sent.
        service: The settings.

    Returns:
        See ``_public``.
    """
    service.replace(new)
    logging_setup.apply_level(logging_setup.effective_level())
    return _public(new, service)


@router.put("/show-welcome", response_model=ShowWelcomeAnswer, response_model_exclude_unset=True)
def set_show_welcome(req: ShowWelcomeRequest, service: Service) -> dict:
    """Changes only whether the welcome page is shown when the app opens: what its tick does.

    \f

    Args:
        req: Whether to show it.
        service: The settings.

    Returns:
        What was saved.
    """
    settings = service.load()
    settings.GENERAL.show_welcome = req.show
    service.save(settings)
    return {"show_welcome": req.show}


@router.get("/log", response_class=Response, responses={200: {"content": {"text/plain": {}}}})
def download_log() -> Response:
    """The current log file, to attach to a bug report.

    \f

    Returns:
        The file, as an attachment.

    Raises:
        HTTPException: 404 if there is no log yet.
    """
    log = logging_setup.log_snapshot()
    if log is None:
        raise HTTPException(404, "There's no log file yet.")
    name, content = log
    return Response(content, media_type="text/plain", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@router.delete("/log", response_model=DeletedLogAnswer, response_model_exclude_unset=True)
def delete_log() -> dict:
    """Deletes the log file and its rotated copies; logging goes on, into a new one.

    \f

    Returns:
        How many were deleted.
    """
    return {"deleted": logging_setup.clear_log()}


def _configs(service: SettingsService) -> list[dict]:
    """The configs as the API answers them.

    Args:
        service: The settings.

    Returns:
        One dict each.
    """
    return [asdict(config) for config in service.list_configs()]


@router.get("/configs", response_model=list[ConfigFileAnswer], response_model_exclude_unset=True)
def get_configs(service: Service) -> list[dict]:
    """Every settings file the user can switch to, the one in use flagged.

    \f

    Args:
        service: The settings.

    Returns:
        The configs.
    """
    return _configs(service)


@router.post("/configs", response_model=list[ConfigFileAnswer], response_model_exclude_unset=True)
def add_config(req: NewConfigRequest, service: Service) -> list[dict]:
    """Writes a new settings file with the default values, without making it the active one.

    \f

    Args:
        req: Its name.
        service: The settings.

    Returns:
        The updated list.

    Raises:
        HTTPException: 400 if the name has no letters or digits.
    """
    try:
        service.create_config(req.name)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return _configs(service)


@router.post("/configs/{config_id}/activate", response_model=list[ConfigFileAnswer], response_model_exclude_unset=True)
def activate_config(config_id: str, service: Service) -> list[dict]:
    """Makes a config the settings file the whole app reads and saves.

    \f

    Args:
        config_id: Its id.
        service: The settings.

    Returns:
        The updated list.

    Raises:
        HTTPException: 404 if there is no such config.
    """
    try:
        service.set_active_config(config_id)
    except KeyError:
        raise HTTPException(404, f"There's no config {config_id!r}.") from None
    return _configs(service)


def _existing_config_file(config_id: str, service: SettingsService):
    """The file of a config that is written.

    Args:
        config_id: Its id.
        service: The settings.

    Returns:
        Its path.

    Raises:
        HTTPException: 404 if there is no such config, or it was never written.
    """
    try:
        path = service.saved_config_file(config_id)
    except KeyError:
        raise HTTPException(404, f"There's no config {config_id!r}.") from None
    if path is None:
        raise HTTPException(404, "There's no settings file yet.")
    return path


@router.get("/configs/{config_id}/download", response_class=FileResponse, responses={200: {"content": {"application/toml": {}}}})
def download_config(config_id: str, service: Service) -> FileResponse:
    """The settings file itself, as saved, secrets included: it is a backup of the user's own file.

    \f

    Args:
        config_id: Its id.
        service: The settings.

    Returns:
        The file, as an attachment.

    Raises:
        HTTPException: 404 if there is no such config, or it was never written.
    """
    path = _existing_config_file(config_id, service)
    return FileResponse(path, media_type="application/toml", filename=path.name)


@router.post("/configs/{config_id}/open-folder", response_model=OpenedConfigFolderAnswer, response_model_exclude_unset=True)
def open_config_folder(config_id: str, service: Service, products: FromDishka[ProductMetadataService]) -> dict:
    """Opens the folder of a settings file in the file manager of the computer.

    \f

    Args:
        config_id: Its id.
        service: The settings.
        products: Opens the folder.

    Returns:
        That it was opened.

    Raises:
        HTTPException: 404 if there is no such config, or it was never written.
    """
    path = _existing_config_file(config_id, service)
    try:
        products.open_folder(path.parent)
    except FileNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(500, f"Could not open the folder: {exc}") from exc
    return {"ok": True}
