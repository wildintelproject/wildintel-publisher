"""The commands of ``camtrapdp``: the defaults of any Camtrap DP (title, description, licence), wherever it comes from."""
import typer

from wildintel_publisher.entrypoints.cli.config_commands import build_section_config_app
from wildintel_publisher.entrypoints.config import CamtrapDPSettings

app = typer.Typer(help="Defaults for any Camtrap DP (title, description, license).")
app.add_typer(build_section_config_app("CAMTRAPDP", CamtrapDPSettings), name="config")
