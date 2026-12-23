"""Where the modules are put together: the one place that chooses each adapter."""
from wildintel_publisher.entrypoints.wiring.container import make_app_container
from wildintel_publisher.entrypoints.wiring.gbif import GBIFProvider, build_gbif
from wildintel_publisher.entrypoints.wiring.hfh import HFHProvider, build_hfh
from wildintel_publisher.entrypoints.wiring.reports import ReportsProvider, build_reports
from wildintel_publisher.entrypoints.wiring.s3 import S3Provider, build_s3
from wildintel_publisher.entrypoints.wiring.sessions import SessionsProvider, build_sessions
from wildintel_publisher.entrypoints.wiring.settings import SettingsProvider, build_settings

from wildintel_publisher.entrypoints.wiring.sources import (
    SourcesProvider,
    build_agouti,
    build_camtrap_source,
    build_software_source,
    build_trapper,
)

from wildintel_publisher.entrypoints.wiring.zenodo import ZenodoProvider, build_zenodo

from wildintel_publisher.entrypoints.wiring.b2share import B2ShareProvider, build_b2share

from wildintel_publisher.entrypoints.wiring.publishing import PublishingProvider, build_publishing

from wildintel_publisher.entrypoints.wiring.products import (
    ProductsProvider,
    build_galleries,
    build_software,
    build_models,
    build_product_metadata,
    build_yolo,
)
from wildintel_publisher.entrypoints.wiring.publications import PublicationsProvider, build_publications

from wildintel_publisher.entrypoints.wiring.backup import BackupProvider, build_backup

from wildintel_publisher.entrypoints.wiring.flows import FlowsProvider, build_flows
from wildintel_publisher.entrypoints.wiring.files import FilesProvider, build_files
from wildintel_publisher.entrypoints.wiring.updates import UpdatesProvider, build_updates

__all__ = ["FilesProvider", "build_files", "UpdatesProvider", "build_updates", "FlowsProvider", "build_flows", "BackupProvider", "build_backup", "ProductsProvider", "build_product_metadata", "build_yolo", "build_models", "build_galleries", "build_software", "PublicationsProvider", "build_publications", "build_agouti", "PublishingProvider", "build_publishing", "B2ShareProvider", "build_b2share", "ZenodoProvider", "build_zenodo", "HFHProvider", "build_hfh", "SourcesProvider", "build_camtrap_source", "build_software_source", "build_trapper", "GBIFProvider", "build_gbif", "ReportsProvider", "S3Provider", "SessionsProvider", "SettingsProvider", "build_reports", "build_s3", "build_sessions",
           "build_settings", "make_app_container"]
