"""Products, put together; and what their adapters need from the settings and from `sources`."""
from __future__ import annotations

from pathlib import Path

from dishka import Provider, Scope, provide

from wildintel_publisher.entrypoints import config
from wildintel_publisher.entrypoints.wiring.reports import build_reports
from wildintel_publisher.entrypoints.wiring.sessions import build_sessions
from wildintel_publisher.modules.products.application.metadata import MetadataUseCases
from wildintel_publisher.modules.products.application.yolo import YoloUseCases
from wildintel_publisher.modules.products.domain.ports import ProductMetadataService, YoloService
from wildintel_publisher.modules.products.infrastructure import camtrapdp_adapter, software_adapter
from wildintel_publisher.modules.products.infrastructure.desktop import SystemDesktop
from wildintel_publisher.modules.products.infrastructure.product_store import DiskProductStore
from wildintel_publisher.modules.products.infrastructure.yolo_datasets import DiskYoloDatasets
from wildintel_publisher.modules.sources.infrastructure import git_source


def _checkout_matching_tag(repository: Path, version: str) -> str | None:
    return git_source.checkout_matching_tag(repository, version)


# The settings are read each time: they can change while the app runs.
camtrapdp_adapter.use_download_workers(lambda: config.load_settings().TRAPPER.download_workers)
software_adapter.use_tag_checkout(_checkout_matching_tag)


def build_product_metadata() -> ProductMetadataService:
    return MetadataUseCases(DiskProductStore(), SystemDesktop())


def build_yolo() -> YoloService:
    return YoloUseCases(DiskYoloDatasets(), build_sessions(), build_reports())


class ProductsProvider(Provider):
    @provide(scope=Scope.APP)
    def metadata(self) -> ProductMetadataService:
        return build_product_metadata()

    @provide(scope=Scope.APP)
    def yolo(self) -> YoloService:
        return build_yolo()
