"""Crossing the DOIs: after uploading everywhere and before releasing anywhere, each repository's CITATION.cff gets the
DOIs reserved by the others (Zenodo and B2SHARE reserve theirs on upload). A repository without its own (HFH) cites the
primary one in its README too. Only CITATION.cff, README.md, the checksums and the record of each repository are
needed, not its whole build folder."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from wildintel_publisher.modules.products.domain.envelope import CHECKSUM_FILENAME
from wildintel_publisher.modules.products.domain.ports import ProductExport
from wildintel_publisher.modules.publishing.domain.doi import (
    REPO_LABELS,
    REPO_RULES,
    RepoIdentifier,
    identifier_of,
    primary_source,
    provides_doi,
)
from wildintel_publisher.modules.publishing.domain.ports import PublicationFiles


class DoiCrossing:
    """Reads the DOI each repository reserved and writes it in the citation of the others."""

    def __init__(self, files: PublicationFiles, export: ProductExport) -> None:
        self._files, self._export = files, export

    def collect_identifiers(self, outputs: dict[str, Path]) -> list[RepoIdentifier]:
        """The DOIs of the folders' records.

        Args:
            outputs: {repository: the folder with its record}.
        """
        found = []
        for repo, folder in outputs.items():
            if not provides_doi(repo):
                continue
            record = folder / REPO_RULES[repo].RECORD_FILENAME
            if self._files.is_file(record):
                identifier = identifier_of(repo, self._files.read_json(record))
                if identifier:
                    found.append(identifier)
        return found

    def populate(
        self, outputs: dict[str, Path], *, primary_doi_source: Optional[str] = None,
        checksums_paths: Optional[dict[str, Path]] = None,
    ) -> dict[str, bool]:
        """Writes in each folder's citation the DOIs of the other repositories.

        Args:
            outputs: {repository: its folder}.
            primary_doi_source: The repository whose DOI is the main one of those without their own.
            checksums_paths: The checksums file of each, if it is not in its folder.

        Returns:
            {repository: whether its files changed}.
        """
        identifiers = self.collect_identifiers(outputs)
        changed = {repo: False for repo in outputs}
        for repo, folder in outputs.items():
            others = [i for i in identifiers if i.repo != repo]
            if not others:
                continue
            primary = primary_source(repo, primary_doi_source, others)
            citation, readme = folder / "CITATION.cff", folder / "README.md"
            # Only what changed is hashed again.
            changed_files: dict[str, Path] = {}
            for identifier in others:
                as_primary = not provides_doi(repo) and identifier.repo == primary
                if self._export.add_identifier(
                    citation, value=identifier.value, kind="doi", url=identifier.url,
                    description=f"{REPO_LABELS.get(identifier.repo, identifier.repo)} DOI", allow_as_primary=as_primary,
                ):
                    changed_files["CITATION.cff"] = citation
                if as_primary and self._export.set_readme_citation_url(readme, identifier.url):
                    changed_files["README.md"] = readme
            if changed_files:
                checksums = (checksums_paths or {}).get(repo) or folder / CHECKSUM_FILENAME
                self._export.update_checksums(checksums, changed_files)
            changed[repo] = bool(changed_files)
        return changed
