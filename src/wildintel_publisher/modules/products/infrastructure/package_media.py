"""PackageMedia on the files of a package."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from wildintel_publisher.modules.products.domain.ports import PackageMedia
from wildintel_publisher.modules.products.domain.tables import image_bucket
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
        return sorted(p for p in found if p.is_file())

    def content_hash(self, path: Path) -> str:
        """See ``PackageMedia.content_hash``."""
        return common.sha1_file(path)

    def point_to(self, package_dir: Path, content_hashes: dict[str, str], url_for_hash: Callable[[str], str]) -> int:
        """See ``PackageMedia.point_to``."""
        return common.rewrite_media_filepaths_to_s3(package_dir, content_hashes, url_for_hash)
