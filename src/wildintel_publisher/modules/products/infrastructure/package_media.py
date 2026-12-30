"""PackageMedia on the files of a package."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Callable

from wildintel_publisher.modules.products.domain import camtrapdp_checks
from wildintel_publisher.modules.products.domain.envelope import MEDIA_MANIFEST_FILENAME
from wildintel_publisher.modules.products.domain.ports import PackageMedia
from wildintel_publisher.modules.products.domain.tables import image_bucket
from wildintel_publisher.shared.documents import Document
from wildintel_publisher.modules.products.infrastructure.yolo_adapter import remove_gps_from_image
from wildintel_publisher.modules.products.infrastructure import common


class FilePackageMedia(PackageMedia):
    """``PackageMedia`` on the files of a package."""
    def has_media_table(self, package_dir: Path) -> bool:
        """See ``PackageMedia.has_media_table``."""
        return (package_dir / "media.csv").is_file()

    def download_public(
        self, package_dir: Path, *, source_dir: Path, retry_attempts: int, retry_wait_seconds: float, workers: int,
    ) -> list[tuple[str, str]]:
        # only_public: media.csv is not filtered to filePublic=true yet (each repository's build does that later), and a
        # non-public image must never reach a public bucket.
        """See ``PackageMedia.download_public``.

        Only public images: media.csv is not filtered yet at this point, and a private image must never reach a public bucket.
        """
        return common.download_public_images(
            package_dir, input_dir=source_dir, retry_attempts=retry_attempts, retry_wait_seconds=retry_wait_seconds,
            only_public=True, workers=workers,
        )["failures"]

    def downloaded(self, package_dir: Path) -> list[Path]:
        """See ``PackageMedia.downloaded``."""
        # Only the files of the public rows: the folder may hold others, and private ones must never reach a public bucket.
        fieldnames, rows = common.read_csv(package_dir / common.MEDIA_CSV_FILENAME)
        if common.FILE_PUBLIC_COLUMN in fieldnames:
            rows = [r for r in rows if r.get(common.FILE_PUBLIC_COLUMN, "").strip().lower() in common.TRUTHY_VALUES]
        names = {r.get(common.FILE_NAME_COLUMN) or r.get(common.MEDIA_ID_COLUMN) for r in rows}
        images = package_dir / common.IMAGES_DIRNAME
        found = (images / image_bucket(name) / name for name in names if name and name == Path(name).name)
        files = sorted(p for p in found if p.is_file())
        if common.coordinates_are_anonymised(package_dir):
            for path in files:
                remove_gps_from_image(path)  # before it goes to a public bucket
        return files

    def content_hash(self, path: Path) -> str:
        """See ``PackageMedia.content_hash``."""
        return common.sha1_file(path)

    def build_remote_zip(self, package_dir: Path, work_dir: Path) -> Document:
        """See ``PackageMedia.build_remote_zip``."""
        common.copy_core_camtrapdp_files(package_dir, work_dir)
        public_ids = common.keep_only_public_media(work_dir)
        common.drop_observations_of_removed_media(work_dir, public_ids)
        common.validate_camtrap_dp(work_dir)
        datapackage = common.read_datapackage_metadata(work_dir)
        tables = [
            common.read_csv(work_dir / name)[1] if (work_dir / name).is_file() else []
            for name in (common.DEPLOYMENTS_CSV_FILENAME, common.MEDIA_CSV_FILENAME, common.OBSERVATIONS_CSV_FILENAME)
        ]
        found = camtrapdp_checks.check_package(datapackage, *tables, public_urls=True)
        zip_path = common.write_remote_zip(work_dir)
        return {
            "zip": str(zip_path), "name": datapackage.get("name"), "version": datapackage.get("version"),
            "errors": [c.message for c in found if c.severity == "error"],
            "warnings": [c.message for c in found if c.severity == "warning"],
        }

    def distinct_file_names(self, package_dir: Path) -> bytes | None:
        """See ``PackageMedia.distinct_file_names``."""
        media_csv = package_dir / common.MEDIA_CSV_FILENAME
        before = media_csv.read_bytes() if media_csv.is_file() else None
        return before if common.make_file_names_distinct(package_dir) else None

    def restore_table(self, package_dir: Path, table: bytes) -> None:
        """See ``PackageMedia.restore_table``."""
        (package_dir / common.MEDIA_CSV_FILENAME).write_bytes(table)

    def public_rows(self, package_dir: Path) -> list[dict[str, str]]:
        """See ``PackageMedia.public_rows``."""
        fieldnames, rows = common.read_csv(package_dir / common.MEDIA_CSV_FILENAME)
        if common.FILE_PUBLIC_COLUMN in fieldnames:
            rows = [r for r in rows if r.get(common.FILE_PUBLIC_COLUMN, "").strip().lower() in common.TRUTHY_VALUES]
        return [
            {"mediaID": r.get(common.MEDIA_ID_COLUMN, ""), "fileName": r.get(common.FILE_NAME_COLUMN, ""), "filePath": r.get(common.FILE_PATH_COLUMN, "")}
            for r in rows
        ]

    def sha256(self, path: Path) -> str:
        """See ``PackageMedia.sha256``."""
        return common.sha256_file(path)

    def write_manifest(self, package_dir: Path, manifest: Document) -> Path:
        """See ``PackageMedia.write_manifest``."""
        target = package_dir / MEDIA_MANIFEST_FILENAME
        target.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        return target

    def point_to(self, package_dir: Path, content_hashes: dict[str, str], url_for_hash: Callable[[str], str]) -> int:
        """See ``PackageMedia.point_to``."""
        return common.rewrite_media_filepaths_to_s3(package_dir, content_hashes, url_for_hash)
