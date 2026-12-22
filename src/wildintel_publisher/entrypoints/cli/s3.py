"""Commands of the S3 hosting."""
from __future__ import annotations

import logging
from pathlib import Path

import typer
from rich.console import Console

from wildintel_publisher.entrypoints.cli.services import service
from wildintel_publisher.modules.s3.domain.ports import S3Service

app = typer.Typer(help="Host what a package needs in S3-compatible buckets.", no_args_is_help=True)
console = Console()


@app.command("publish-archive")
def publish_archive(
    input_dir: str = typer.Option(..., "--input-dir", help="Directory with the Camtrap DP, its images already hosted."),
    remote_id: str = typer.Option(..., "--remote-id", help="Id of a saved S3 remote that holds archives (see the settings page)."),
    dry_run: bool = typer.Option(False, "--dry-run", help="Build and check everything, upload nothing."),
) -> None:
    """Hosts the camtrapdp-remote.zip that GBIF reads, in a bucket of archives other than the one of the images.

    It lives at <prefix>/<name>/<version>/camtrapdp-remote.zip, with the name and version of datapackage.json, and is never
    overwritten. Its address is what `gbif register --archive-url` takes. Nothing is uploaded if GBIF would refuse the archive or
    drop its records.
    """
    s3 = service(S3Service)
    try:
        result = s3.publish_archive(input_dir=Path(input_dir), dry_run=dry_run, **s3.remote_upload_config(remote_id, "archives"))
    except Exception as exc:
        logging.error("%s", exc)
        raise typer.Exit(1) from exc
    for warning in result["warnings"]:
        console.print(f"[yellow]⚠[/yellow] {warning}")
    if dry_run:
        state = "is already there" if result["already_there"] else "would be uploaded"
        console.print(f"[yellow]Dry run.[/yellow] {result['key']} {state}.")
    else:
        console.print(f"[green]✔[/green] Hosted at {result['url']}")
    console.print(f"Archive URL for GBIF: {result['url']}")
