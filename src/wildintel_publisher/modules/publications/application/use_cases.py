"""The record of publications, over a store, the sessions and the products."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Optional

from wildintel_publisher.modules.publications.domain import record as rules
from wildintel_publisher.modules.publications.domain.ports import ProductFacts, PublicationsService, RecordStore
from wildintel_publisher.modules.sessions.domain.ports import SessionsService
from wildintel_publisher.shared.errors import InvalidRequest

# Where a session keeps what the record needs.
RECORD_ID = "record_id"
CHECKS = "checks"
SOURCE_VALUES = "source_values"


class PublicationsUseCases(PublicationsService):
    """See ``PublicationsService``."""

    def __init__(self, store: RecordStore, sessions: SessionsService, facts: ProductFacts, now: Callable[[], str]) -> None:
        """Puts the use cases together.

        Args:
            store: The records.
            sessions: The sessions.
            facts: What is read of a product.
            now: The time, as it is written in a record.
        """
        self._store, self._sessions, self._facts, self._now = store, sessions, facts, now

    def list_records(self) -> list[dict]:
        """See ``PublicationsService.list_records``."""
        return sorted(self._store.all(), key=lambda r: r.get("updated_at") or "", reverse=True)

    def get_record(self, record_id: str) -> dict:
        """See ``PublicationsService.get_record``."""
        record = self._store.get(record_id)
        if record is None:
            raise KeyError(f"No record of publication {record_id!r}.")
        return record

    def check_record(self, record: dict) -> None:
        """See ``PublicationsService.check_record``."""
        self._store.check(record)

    def put_record(self, record: dict) -> None:
        """See ``PublicationsService.put_record``."""
        self._store.check(record)
        self._store.save(record)

    def forget(self, record_id: str) -> None:
        """See ``PublicationsService.forget``."""
        self._store.delete(record_id)

    def _noted(self, manifest: dict) -> dict:
        """What a session has noted of its source.

        What was noted of another source is not it: the user may have picked another folder in the same session.

        Args:
            manifest: The session.

        Returns:
            The values by section.
        """
        noted = manifest.get(SOURCE_VALUES) or {}
        if noted.get("params") != (manifest.get("fetch") or {}).get("params"):
            return {}
        return noted.get("sections") or {}

    def note_source_values(self, session_id: str, section: str, fields: dict) -> None:
        """See ``PublicationsService.note_source_values``."""
        manifest = self._sessions.read_manifest(session_id)
        if manifest is None:
            return
        sections = self._noted(manifest)
        values = rules.values_of(section, fields)
        if section == "metadata":
            # Only what is being edited: the rest of metadata.json follows the files of the product.
            values = {key: value for key, value in values.items() if key in fields}
        # A field first edited later, as those that fill a gap, is added to what the section already has.
        sections[section] = {**values, **sections.get(section, {})}
        params = (manifest.get("fetch") or {}).get("params")
        self._sessions.write_manifest(session_id, {**manifest, SOURCE_VALUES: {"params": params, "sections": sections}})

    def note_checks(self, session_id: str, strictness: dict[str, str]) -> None:
        """See ``PublicationsService.note_checks``."""
        manifest = self._sessions.read_manifest(session_id)
        if manifest is not None:
            self._sessions.write_manifest(session_id, {**manifest, CHECKS: dict(strictness)})

    def link_session(self, session_id: str, record_id: str | None) -> None:
        """See ``PublicationsService.link_session``."""
        manifest = self._sessions.read_manifest(session_id)
        if manifest is not None and manifest.get(RECORD_ID) != record_id:
            self._sessions.write_manifest(session_id, {**manifest, RECORD_ID: record_id})

    def _record_followed(self, manifest: dict, targets: list[dict], configs: list[dict], product_type: str) -> Optional[dict]:
        """The record a publication is a new version of.

        A rehearsal in a sandbox and a real publication are never written in the same record.

        Args:
            manifest: The session.
            targets: What was published.
            configs: How it was asked.
            product_type: The type of the product.

        Returns:
            It, or None.
        """
        sandbox = rules.is_sandbox(targets)

        def fits(record: dict) -> bool:
            return record["product_type"] == product_type and record["sandbox"] == sandbox

        linked = self._store.get(manifest.get(RECORD_ID) or "")
        if linked is not None and fits(linked):
            return linked
        return next((r for r in self._store.all() if fits(r) and rules.follows(r, targets, configs)), None)

    def record_publication(
        self, session_id: str, input_dir: Path, configs: list[dict], statuses: dict[str, dict], *, version: str | None = None,
        primary_doi_source: str | None = None,
    ) -> Optional[str]:
        """See ``PublicationsService.record_publication``."""
        targets = rules.targets_of(configs, statuses)
        if not targets:
            return None
        manifest = self._sessions.read_manifest(session_id) or {}
        metadata = self._facts.metadata(input_dir)
        product_type = metadata.get("product_type") or manifest.get("product_type")
        if not product_type:
            raise InvalidRequest(f"The type of the product in {input_dir} is not known: it cannot be recorded.")
        now = self._now()
        existing = self._record_followed(manifest, targets, configs, product_type)
        linked = self._store.get(manifest.get(RECORD_ID) or "")
        record = existing or {
            "id": self._store.new_id(), "product_type": product_type, "sandbox": rules.is_sandbox(targets),
            "source": None, "changes": {}, "options": {}, "versions": [], "created_at": now,
        }
        # What was edited in an earlier run and not edited again is still the user's change.
        changes = dict((existing or linked or {}).get("changes") or {})
        for section, source in self._noted(manifest).items():
            final = rules.values_of(section, self._facts.fields(input_dir, section))
            fresh = rules.changes_between(source, final)
            kept = {f: c for f, c in changes.get(section, {}).items() if f not in source}
            changes[section] = {**kept, **fresh}
        record = {
            **record,
            "title": metadata.get("title") or record.get("title") or input_dir.name,
            "source": rules.source_of(manifest) or record.get("source"),
            "changes": {section: c for section, c in changes.items() if c},
            "options": rules.options_of(manifest) or record.get("options") or {},
            "updated_at": now,
        }
        published = version or metadata.get("version")
        record["recipe"] = rules.recipe_of(
            record.get("recipe"), configs, primary_doi_source=primary_doi_source, checks=manifest.get(CHECKS),
            same_version=bool(record["versions"]) and record["versions"][-1].get("version") == published,
        )
        record = rules.with_version(record, {
            "version": published, "published_at": now,
            "counts": self._facts.counts(input_dir, product_type), "targets": targets,
        })
        self._store.save(record)
        return record["id"]

    def add_published(self, product_type: str, found: dict) -> dict:
        """See ``PublicationsService.add_published``."""
        targets = []
        for repo in ("hfh", "zenodo", "b2share", "gbif"):
            item = found.get(repo)
            if not item:
                continue
            identifier = item.get("repo_id") or item.get("record_id") or item.get("dataset_key")
            targets.append({
                "repo": repo, "id": identifier, "environment": item.get("environment"), "url": item.get("url"),
                "doi": item.get("doi"), "pid": None,
            })
        if not targets:
            raise InvalidRequest("Nothing published was found with that identifier.")
        sandbox = rules.is_sandbox(targets)
        if any(r["sandbox"] == sandbox and rules.follows(r, targets) for r in self._store.all()):
            raise InvalidRequest("It is already in the list of published products.")
        now = self._now()
        record = {
            "id": self._store.new_id(), "product_type": product_type, "sandbox": sandbox,
            "title": found.get("title") or targets[0]["id"], "source": None, "changes": {}, "options": {},
            "versions": [{"version": found.get("version"), "published_at": None, "counts": {}, "targets": targets}],
            "created_at": now, "updated_at": now,
        }
        self._store.save(record)
        return record

    def apply_changes(self, record_id: str, section: str, fields: dict) -> dict:
        """See ``PublicationsService.apply_changes``."""
        changes = (self.get_record(record_id).get("changes") or {}).get(section) or {}
        values, conflicts = rules.overlay(changes, rules.values_of(section, fields))
        return {"values": values, "conflicts": conflicts}

    def compare(self, record_id: str, input_dir: Path) -> dict:
        """See ``PublicationsService.compare``."""
        record = self.get_record(record_id)
        last = record["versions"][-1] if record["versions"] else {}
        return {
            "previous_version": last.get("version"), "previous": last.get("counts") or {},
            "current": self._facts.counts(input_dir, record["product_type"]),
        }
