"""The container of the app: every module's provider (Dishka)."""
from __future__ import annotations

from dishka import Container, make_container

from wildintel_publisher.entrypoints.wiring.b2share import B2ShareProvider
from wildintel_publisher.entrypoints.wiring.flows import FlowsProvider
from wildintel_publisher.entrypoints.wiring.backup import BackupProvider
from wildintel_publisher.entrypoints.wiring.publications import PublicationsProvider
from wildintel_publisher.entrypoints.wiring.publishing import PublishingProvider
from wildintel_publisher.entrypoints.wiring.products import ProductsProvider
from wildintel_publisher.entrypoints.wiring.gbif import GBIFProvider
from wildintel_publisher.entrypoints.wiring.hfh import HFHProvider
from wildintel_publisher.entrypoints.wiring.reports import ReportsProvider
from wildintel_publisher.entrypoints.wiring.s3 import S3Provider
from wildintel_publisher.entrypoints.wiring.sessions import SessionsProvider
from wildintel_publisher.entrypoints.wiring.settings import SettingsProvider
from wildintel_publisher.entrypoints.wiring.sources import SourcesProvider
from wildintel_publisher.entrypoints.wiring.say import Say, log_say, terminal_say
from wildintel_publisher.entrypoints.wiring.zenodo import ZenodoProvider
from wildintel_publisher.entrypoints.wiring.updates import UpdatesProvider
from wildintel_publisher.entrypoints.wiring.files import FilesProvider


def _container(say: Say) -> Container:
    """The container with the provider of every module.

    Args:
        say: Where the services say what they do.

    Returns:
        It.
    """
    return make_container(
        ReportsProvider(),
        FilesProvider(),
        UpdatesProvider(),
        SessionsProvider(),
        SettingsProvider(),
        S3Provider(),
        GBIFProvider(say),
        SourcesProvider(say),
        HFHProvider(say),
        ZenodoProvider(say),
        B2ShareProvider(say),
        PublishingProvider(say),
        ProductsProvider(),
        PublicationsProvider(),
        BackupProvider(),
        FlowsProvider(say),
    )


def make_app_container() -> Container:
    """The container of the web app, whose services write to the log.

    Returns:
        It.
    """
    return _container(log_say)


def make_cli_container() -> Container:
    """The container of the command line, whose services write to the terminal.

    Returns:
        It.
    """
    return _container(terminal_say)
