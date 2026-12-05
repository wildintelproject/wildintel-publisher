"""CamtrapArchive and ExportCitation on files."""
from __future__ import annotations

import tempfile
import zipfile
from pathlib import Path

from wildintel_publisher.modules.products.domain.ports import CamtrapArchive, ExportCitation
from wildintel_publisher.modules.products.infrastructure import common
from wildintel_publisher.shared.archives import extract_all

CITATION_FILENAME = "CITATION.cff"
README_FILENAME = "README.md"


class ZipCamtrapArchive(CamtrapArchive):
    """``CamtrapArchive`` over a zip file."""
    def validate(self, zip_path: Path) -> list[str]:
        """See ``CamtrapArchive.validate``."""
        with tempfile.TemporaryDirectory(prefix="camtrap-archive-") as tmp:
            with zipfile.ZipFile(zip_path) as zf:
                extract_all(zf, Path(tmp))
            root = common.find_camtrap_dp_root(Path(tmp))
            # patch_missing_profile=False: the package is hosted elsewhere, so patching this throwaway copy would report
            # as valid a file that, where it is, is not.
            common.validate_camtrap_dp(root, patch_missing_profile=False)
            media_csv = root / common.MEDIA_CSV_FILENAME
            if not media_csv.is_file():
                return []
            fieldnames, rows = common.read_csv(media_csv)
            if common.FILE_PATH_COLUMN not in fieldnames:
                return []
            return [row.get(common.FILE_PATH_COLUMN) or "" for row in rows]


class FileExportCitation(ExportCitation):
    """``ExportCitation`` on files."""
    def exists(self, export_dir: Path) -> bool:
        """See ``ExportCitation.exists``."""
        return (export_dir / CITATION_FILENAME).is_file()

    def cite_doi(self, export_dir: Path, *, doi: str, url: str, description: str, checksums_path: Path | None = None) -> None:
        """See ``ExportCitation.cite_doi``."""
        citation, readme = export_dir / CITATION_FILENAME, export_dir / README_FILENAME
        # Only the files that changed are hashed again: the rest of the export may not be on disk any more, and hashing
        # it all would leave the checksums silently incomplete.
        changed: dict[str, Path] = {}
        if common.patch_citation_with_identifier(citation, value=doi, kind="doi", url=url, description=description):
            changed[CITATION_FILENAME] = citation
        if common.patch_readme_citation_url(readme, url):
            changed[README_FILENAME] = readme
        if changed:
            common.update_checksums_entries(checksums_path or (export_dir / common.CHECKSUM_FILENAME), changed)

    def published_files(self, export_dir: Path, *, checksums_path: Path | None = None) -> list[tuple[str, Path]]:
        """See ``ExportCitation.published_files``."""
        candidates = [
            (CITATION_FILENAME, export_dir / CITATION_FILENAME),
            (README_FILENAME, export_dir / README_FILENAME),
            (common.CHECKSUM_FILENAME, checksums_path or (export_dir / common.CHECKSUM_FILENAME)),
        ]
        return [(name, path) for name, path in candidates if path.is_file()]
