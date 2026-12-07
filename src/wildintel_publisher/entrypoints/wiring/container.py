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
from wildintel_publisher.entrypoints.wiring.zenodo import ZenodoProvider


def make_app_container() -> Container:
    """The container with the provider of every module.

    Returns:
        It.
    """
    return make_container(ReportsProvider(), SessionsProvider(), SettingsProvider(), S3Provider(), GBIFProvider(), SourcesProvider(), HFHProvider(), ZenodoProvider(), B2ShareProvider(), PublishingProvider(), ProductsProvider(), PublicationsProvider(), BackupProvider(), FlowsProvider())
