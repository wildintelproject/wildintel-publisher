"""ProductExport on files, with the adapter of each type."""
from __future__ import annotations

from pathlib import Path

from wildintel_publisher.modules.products.domain.ports import ProductExport
from wildintel_publisher.modules.products.infrastructure import common, product, yolo_adapter
from wildintel_publisher.shared.folders import REPO_ROOT

COMMON_TEMPLATES_DIR = REPO_ROOT / "templates" / "common"
LICENSE_TEMPLATE_FILE = COMMON_TEMPLATES_DIR / "LICENSE.j2"
CITATION_TEMPLATE_FILE = COMMON_TEMPLATES_DIR / "CITATION.cff.j2"


class FileProductExport(ProductExport):
    def metadata(self, directory: Path) -> dict:
        return product.read_metadata_json(directory)

    def always_mirrors(self, product_type: str) -> bool:
        return product.get_adapter(product_type).always_mirror

    def ensure_output_dir(self, output_dir: Path, *, overwrite: bool) -> None:
        common.ensure_output_dir(output_dir, overwrite=overwrite)

    def copy_product(
        self, input_dir: Path, export_dir: Path, *, product_type: str, mirror: bool, image_timeout: int,
        media_dir: Path | None = None, media_cache_dir: Path | None = None,
    ) -> None:
        product.get_adapter(product_type).prepare(
            input_dir, export_dir, mirror=mirror, image_timeout=image_timeout,
            media_dir=media_dir, media_cache_dir=media_cache_dir,
        )
        product.copy_metadata_json(input_dir, export_dir)

    def shard_for_hub(self, export_dir: Path) -> tuple[list[str], int]:
        sharded = list(yolo_adapter.shard_large_splits(export_dir))
        # images/<split>/metadata.jsonl lets the Hub's viewer draw the boxes; after sharding, so that it names the
        # folders the images ended up in.
        yolo_adapter.write_hf_metadata_jsonl(export_dir)
        return sharded, yolo_adapter.HFH_MAX_FILES_PER_DIRECTORY

    def write_readme(self, export_dir: Path, product_type: str, context: dict) -> Path:
        path = export_dir / "README.md"
        text = common.render_text_template(
            COMMON_TEMPLATES_DIR / f"README-{product_type}-body.md.j2",
            **context, **product.get_adapter(product_type).readme_context(export_dir),
        )
        path.write_text(text, encoding="utf-8")
        return path

    def write_license(self, export_dir: Path, product_type: str, license: dict) -> None:
        common.write_license(
            LICENSE_TEMPLATE_FILE, export_dir, license_id=license["id"], license_name=license["name"],
            license_url=license["url"], product_type=product_type,
        )

    def write_citation(
        self, export_dir: Path, *, title: str, message: str, authors: list, contact: list, version: str, date_released: str,
        license_id: str, repository_code: str, publisher: dict | None, copyright_holders: list[str],
    ) -> None:
        common.write_citation(
            CITATION_TEMPLATE_FILE, export_dir, title=title, message=message, authors=authors, contact=contact,
            version=version, date_released=date_released, license_id=license_id, repository_code=repository_code,
            publisher=publisher, copyright_holders=copyright_holders,
        )

    def bundle_local_zip(self, input_dir: Path, export_dir: Path, product_type: str, name: str, *, embed_images: bool) -> None:
        product.get_adapter(product_type).bundle_local_zip(input_dir, export_dir, export_dir / name, embed_images=embed_images)

    def write_remote_zip(self, export_dir: Path) -> None:
        common.write_remote_zip(export_dir)

    def write_checksums(self, export_dir: Path) -> None:
        common.write_checksums(export_dir)

    def link_media_to_hub(self, export_dir: Path, product_type: str, repo_id: str) -> int:
        return product.get_adapter(product_type).link_media_to_hfh(export_dir, repo_id)

    def write_homepage(self, export_dir: Path, url: str) -> None:
        product.write_homepage(export_dir, url)

    def copy_core(self, export_dir: Path, target_dir: Path, product_type: str) -> None:
        target_dir.mkdir(parents=True, exist_ok=True)
        product.get_adapter(product_type).extract_core_files(export_dir, target_dir)
        product.copy_metadata_json(export_dir, target_dir)

    def sha256(self, path: Path) -> str:
        return common.sha256_file(path)
