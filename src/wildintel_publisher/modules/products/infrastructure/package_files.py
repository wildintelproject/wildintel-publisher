"""PackageFiles on files."""
from __future__ import annotations

from pathlib import Path

from wildintel_publisher.modules.products.domain.ports import PackageFiles
from wildintel_publisher.modules.products.infrastructure import common


class FilePackageFiles(PackageFiles):
    """``PackageFiles`` on files."""
    def copy_core(self, source_dir: Path, target_dir: Path) -> None:
        """See ``PackageFiles.copy_core``."""
        common.copy_core_camtrapdp_files(source_dir, target_dir)

    def decompress(self, package_dir: Path) -> None:
        """See ``PackageFiles.decompress``."""
        common.decompress_gzipped_tables(package_dir)

    def fix_license(self, package_dir: Path, *, license_id: str, license_name: str | None, license_url: str | None) -> None:
        """See ``PackageFiles.fix_license``."""
        common.fix_datapackage_license(package_dir, license_id=license_id, license_name=license_name, license_url=license_url)

    def validate(self, package_dir: Path) -> None:
        """See ``PackageFiles.validate``."""
        common.validate_camtrap_dp(package_dir)

    def root(self, directory: Path) -> Path:
        """See ``PackageFiles.root``."""
        return common.find_camtrap_dp_root(directory)
