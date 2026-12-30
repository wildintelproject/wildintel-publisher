"""Products, put together; and the product types whose adapter needs something from the settings or from `sources`."""
from __future__ import annotations

from pathlib import Path

from dishka import Provider, Scope, provide

from wildintel_publisher.entrypoints import config
from wildintel_publisher.entrypoints.wiring.reports import build_reports
from wildintel_publisher.entrypoints.wiring.sessions import build_sessions
from wildintel_publisher.modules.products.application.ai_model import ModelUseCases
from wildintel_publisher.modules.products.application.image_gallery import GalleryUseCases
from wildintel_publisher.modules.products.application.metadata import MetadataUseCases
from wildintel_publisher.modules.products.application.software import SoftwareUseCases
from wildintel_publisher.modules.products.application.yolo import YoloUseCases
from wildintel_publisher.modules.products.domain.ports import GalleryService, ModelService, ProductMetadataService, SoftwareService, YoloService
from wildintel_publisher.modules.products.infrastructure import product
from wildintel_publisher.modules.products.infrastructure.camtrapdp_adapter import CamtrapDPAdapter
from wildintel_publisher.modules.products.infrastructure.desktop import SystemDesktop
from wildintel_publisher.modules.products.infrastructure.media_probe import HttpMediaProbe
from wildintel_publisher.modules.products.infrastructure.product_store import DiskProductStore
from wildintel_publisher.modules.products.infrastructure.ai_model_adapter import AIModelAdapter
from wildintel_publisher.modules.products.infrastructure.ai_model_folders import DiskModelFolders
from wildintel_publisher.modules.products.infrastructure.image_gallery_adapter import ImageGalleryAdapter
from wildintel_publisher.modules.products.infrastructure.image_gallery_folders import DiskGalleryFolders
from wildintel_publisher.modules.products.infrastructure.software_adapter import SoftwareAdapter
from wildintel_publisher.modules.products.infrastructure.software_folders import DiskSoftwareFolders
from wildintel_publisher.modules.products.infrastructure.yolo_adapter import YoloAdapter
from wildintel_publisher.modules.products.infrastructure.yolo_datasets import DiskYoloDatasets
from wildintel_publisher.modules.sources.infrastructure import git_source


def _checkout_matching_tag(repository: Path, version: str) -> str | None:
    """Gives the software adapter git's checkout of the tag of a version.

    Args:
        repository: The clone.
        version: The version.

    Returns:
        See ``git_source.checkout_matching_tag``.
    """
    return git_source.checkout_matching_tag(repository, version)


def _refuse_uncommitted(repository: Path, tag: str) -> None:
    """Gives the software adapter git's check that a tag is published as it was committed.

    Args:
        repository: The clone.
        tag: The tag.

    Returns:
        See ``git_source.refuse_uncommitted``.
    """
    git_source.refuse_uncommitted(repository, tag)


product.register_adapter(YoloAdapter())
product.register_adapter(CamtrapDPAdapter(download_workers=lambda: config.load_settings().TRAPPER.download_workers))
product.register_adapter(SoftwareAdapter(checkout_tag=_checkout_matching_tag, refuse_uncommitted=_refuse_uncommitted))
product.register_adapter(AIModelAdapter())
product.register_adapter(ImageGalleryAdapter())


def build_product_metadata() -> ProductMetadataService:
    """The metadata use cases over the products on disk.

    Returns:
        Them.
    """
    return MetadataUseCases(DiskProductStore(), SystemDesktop(), HttpMediaProbe())


def build_yolo() -> YoloService:
    """The YOLO use cases, with the sessions and the reports.

    Returns:
        Them.
    """
    return YoloUseCases(DiskYoloDatasets(), build_sessions(), build_reports())


def build_models() -> ModelService:
    """The AI model use cases, with the sessions.

    Returns:
        Them.
    """
    return ModelUseCases(DiskModelFolders(), build_sessions())


def build_galleries() -> GalleryService:
    """The image gallery use cases, with the sessions.

    Returns:
        Them.
    """
    return GalleryUseCases(DiskGalleryFolders(), build_sessions())


def build_software() -> SoftwareService:
    """The software application use cases, with the sessions.

    Returns:
        Them.
    """
    return SoftwareUseCases(DiskSoftwareFolders(), build_sessions())


class ProductsProvider(Provider):
    """Gives the contracts of products to the routers."""

    @provide(scope=Scope.APP)
    def metadata(self) -> ProductMetadataService:
        """One for the whole app."""
        return build_product_metadata()

    @provide(scope=Scope.APP)
    def yolo(self) -> YoloService:
        """One for the whole app."""
        return build_yolo()

    @provide(scope=Scope.APP)
    def models(self) -> ModelService:
        """One for the whole app."""
        return build_models()

    @provide(scope=Scope.APP)
    def galleries(self) -> GalleryService:
        """One for the whole app."""
        return build_galleries()

    @provide(scope=Scope.APP)
    def software(self) -> SoftwareService:
        """One for the whole app."""
        return build_software()
