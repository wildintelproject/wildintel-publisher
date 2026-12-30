"""ProductExport on files, with the adapter of each type."""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional

from wildintel_publisher.modules.products.domain.ports import ProductExport
from wildintel_publisher.modules.products.infrastructure import common, image_gallery_adapter, product, yolo_adapter
from wildintel_publisher.shared.folders import REPO_ROOT

COMMON_TEMPLATES_DIR = REPO_ROOT / "templates" / "common"
LICENSE_TEMPLATE_FILE = COMMON_TEMPLATES_DIR / "LICENSE.j2"
CITATION_TEMPLATE_FILE = COMMON_TEMPLATES_DIR / "CITATION.cff.j2"


class FileProductExport(ProductExport):
    """``ProductExport`` on files, with the adapter of each type.

    Args:
        readme_extras: Gives, for a type of product, the texts the settings add to its README (such as the end of its acknowledgements).
    """
    def __init__(self, readme_extras: Optional[Callable[[str], dict[str, str]]] = None) -> None:
        self._readme_extras = readme_extras

    def metadata(self, directory: Path) -> dict:
        """See ``ProductExport.metadata``."""
        return product.read_metadata_json(directory)

    def always_mirrors(self, product_type: str) -> bool:
        """See ``ProductExport.always_mirrors``."""
        return product.get_adapter(product_type).always_mirror

    def ensure_output_dir(self, output_dir: Path, *, overwrite: bool, source: Path | None = None, media_dir: Path | None = None) -> None:
        """See ``ProductExport.ensure_output_dir``."""
        common.ensure_output_dir(output_dir, overwrite=overwrite, source=source, media_dir=media_dir)

    def copy_product(
        self, input_dir: Path, export_dir: Path, *, product_type: str, mirror: bool, image_timeout: int,
        media_dir: Path | None = None, media_cache_dir: Path | None = None, media_in_place: bool = False,
    ) -> None:
        """See ``ProductExport.copy_product``."""
        product.get_adapter(product_type).prepare(
            input_dir, export_dir, mirror=mirror, image_timeout=image_timeout,
            media_dir=media_dir, media_cache_dir=media_cache_dir,
            **({"media_in_place": True} if media_in_place else {}),
        )
        product.copy_metadata_json(input_dir, export_dir)

    def shard_for_hub(self, export_dir: Path) -> tuple[list[str], int]:
        """See ``ProductExport.shard_for_hub``."""
        if (export_dir / image_gallery_adapter.GALLERY_YAML_FILENAME).is_file():
            return image_gallery_adapter.shard_large_folders(export_dir), image_gallery_adapter.MAX_FILES_PER_FOLDER
        sharded = list(yolo_adapter.shard_large_splits(export_dir))
        # images/<split>/metadata.jsonl lets the Hub's viewer draw the boxes; after sharding, so that it names the
        # folders the images ended up in.
        yolo_adapter.write_hf_metadata_jsonl(export_dir)
        return sharded, yolo_adapter.HFH_MAX_FILES_PER_DIRECTORY

    def write_readme(self, export_dir: Path, product_type: str, context: dict) -> Path:
        """See ``ProductExport.write_readme``."""
        path = export_dir / "README.md"
        text = common.render_text_template(
            COMMON_TEMPLATES_DIR / f"README-{product_type}-body.md.j2",
            product_type=product_type, **context, **product.get_adapter(product_type).readme_context(export_dir),
            **(self._readme_extras(product_type) if self._readme_extras else {}),
        )
        path.write_text(text, encoding="utf-8")
        return path

    def write_license(self, export_dir: Path, product_type: str, license: dict) -> None:
        """See ``ProductExport.write_license``."""
        common.write_license(
            LICENSE_TEMPLATE_FILE, export_dir, license_id=license["id"], license_name=license["name"],
            license_url=license["url"], product_type=product_type,
        )

    def write_citation(
        self, export_dir: Path, *, title: str, message: str | None, authors: list, contact: list, version: str, date_released: str,
        license_id: str, repository_code: str | None, publisher: dict | None, copyright_holders: list[str],
        keywords: list[str] | None = None, product_type: str | None = None,
    ) -> None:
        """See ``ProductExport.write_citation``."""
        common.write_citation(
            CITATION_TEMPLATE_FILE, export_dir, title=title, message=message, authors=authors, contact=contact,
            version=version, date_released=date_released, license_id=license_id, repository_code=repository_code,
            publisher=publisher, copyright_holders=copyright_holders, keywords=keywords, product_type=product_type,
        )

    def bundle_local_zip(self, input_dir: Path, export_dir: Path, product_type: str, name: str, *, embed_images: bool) -> None:
        """See ``ProductExport.bundle_local_zip``."""
        product.get_adapter(product_type).bundle_local_zip(input_dir, export_dir, export_dir / name, embed_images=embed_images)

    def write_remote_zip(self, export_dir: Path) -> None:
        """See ``ProductExport.write_remote_zip``."""
        common.write_remote_zip(export_dir)

    def record_summary(self, export_dir: Path, product_type: str) -> str:
        """See ``ProductExport.record_summary``."""
        return product.get_adapter(product_type).record_summary(export_dir)

    def write_documentation(self, export_dir: Path, product_type: str, folder: str = "") -> list[str]:
        """See ``ProductExport.write_documentation``."""
        return product.get_adapter(product_type).write_documentation(export_dir, folder)

    def write_checksums(self, export_dir: Path) -> None:
        """See ``ProductExport.write_checksums``."""
        common.write_checksums(export_dir)

    def link_media_to_hub(self, export_dir: Path, product_type: str, repo_id: str) -> int:
        """See ``ProductExport.link_media_to_hub``."""
        return product.get_adapter(product_type).link_media_to_hfh(export_dir, repo_id)

    def write_homepage(self, export_dir: Path, url: str) -> None:
        """See ``ProductExport.write_homepage``."""
        product.write_homepage(export_dir, url)

    def copy_core(self, export_dir: Path, target_dir: Path, product_type: str) -> None:
        """See ``ProductExport.copy_core``."""
        target_dir.mkdir(parents=True, exist_ok=True)
        product.get_adapter(product_type).extract_core_files(export_dir, target_dir)
        product.copy_metadata_json(export_dir, target_dir)

    def sha256(self, path: Path) -> str:
        """See ``ProductExport.sha256``."""
        return common.sha256_file(path)

    def fit_images(self, export_dir: Path, *, target_bytes: int, min_edge: int) -> None:
        """See ``ProductExport.fit_images``."""
        common.fit_images_to_size(export_dir / common.IMAGES_DIRNAME, target_bytes=target_bytes, min_edge=min_edge)

    def planned_zip_size(self, export_dir: Path) -> int:
        """See ``ProductExport.planned_zip_size``."""
        return yolo_adapter.plan_zip_parts(export_dir)[0].size

    def check_repository_limits(
        self, export_dir: Path, *, repository: str, max_record_bytes: int | None, max_files: int | None,
        max_file_bytes: int | None, planned: list[tuple[str, int]] | None = None,
    ) -> None:
        """See ``ProductExport.check_repository_limits``."""
        common.check_repository_limits(
            export_dir, repository=repository, max_record_bytes=max_record_bytes, max_files=max_files,
            max_file_bytes=max_file_bytes, planned=planned,
        )

    def drop_zipped_sources(self, export_dir: Path, product_type: str, metadata: dict, zip_name: str) -> None:
        """See ``ProductExport.drop_zipped_sources``."""
        common.cleanup_self_contained_sources(export_dir, product.get_adapter(product_type), metadata, zip_name)

    def add_identifier(
        self, citation_path: Path, *, value: str, kind: str, url: str | None, description: str, allow_as_primary: bool = True,
    ) -> bool:
        """See ``ProductExport.add_identifier``."""
        return common.patch_citation_with_identifier(
            citation_path, value=value, kind=kind, url=url, description=description, allow_as_primary=allow_as_primary,
        )

    def set_readme_citation_url(self, readme_path: Path, url: str) -> bool:
        """See ``ProductExport.set_readme_citation_url``."""
        return common.patch_readme_citation_url(readme_path, url)

    def update_checksums(self, checksums_path: Path, changed: dict[str, Path]) -> bool:
        """See ``ProductExport.update_checksums``."""
        return common.update_checksums_entries(checksums_path, changed)

    def citation_versions(self, urls: dict[str, str]) -> dict[str, str]:
        """See ``ProductExport.citation_versions``."""
        return common.citation_versions(urls)
