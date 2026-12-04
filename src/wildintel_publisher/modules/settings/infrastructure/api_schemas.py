"""The Pydantic schemas the API takes for settings."""
from pydantic import BaseModel


class NewConfigRequest(BaseModel):
    name: str


class ShowWelcomeRequest(BaseModel):
    show: bool
