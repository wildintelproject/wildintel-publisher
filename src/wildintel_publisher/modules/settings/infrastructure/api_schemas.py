"""The Pydantic schemas the API takes for settings."""
from pydantic import BaseModel

from wildintel_publisher.shared.answers import Answer, ExactAnswer


class NewConfigRequest(BaseModel):
    name: str


class ShowWelcomeRequest(BaseModel):
    show: bool


class SettingsAnswer(Answer):
    """The settings, section by section, with each secret as has_<name>. What a section holds is the settings schema's to
    say; only what the web adds is declared apart from it."""

    GENERAL: dict
    CAMTRAPDP: dict
    PRODUCT: dict
    TRAPPER: dict
    AGOUTI: dict
    HFH: dict
    ZENODO: dict
    B2SHARE: dict
    GBIF: dict
    S3: dict


class ShowWelcomeAnswer(ExactAnswer):
    show_welcome: bool


class DeletedLogAnswer(ExactAnswer):
    deleted: int


class ConfigFileAnswer(ExactAnswer):
    id: str
    name: str
    path: str
    active: bool


class OpenedConfigFolderAnswer(ExactAnswer):
    ok: bool
