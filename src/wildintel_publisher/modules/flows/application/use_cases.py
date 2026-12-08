"""The use cases of the flows: the steps before publishing, over the other modules, and then publishing."""
from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any, Optional

from wildintel_publisher.modules.flows.domain import flow as rules
from wildintel_publisher.modules.flows.domain.ports import FlowsService
from wildintel_publisher.modules.products.domain.ports import ProductMetadataService, YoloService
from wildintel_publisher.modules.publications.domain.ports import PublicationsService
from wildintel_publisher.modules.publishing.domain.ports import PublishingService
from wildintel_publisher.modules.sessions.domain.ports import SessionsService
from wildintel_publisher.shared.errors import MissingCredentials, NotPrepared

logger = logging.getLogger(__name__)

_KEY = "flow"


class FlowsUseCases(FlowsService):
    """The contract of the flows."""

    def __init__(
        self, *, publications: PublicationsService, yolo: YoloService, products: ProductMetadataService,
        publishing: PublishingService, sessions: SessionsService, tokens: dict[str, Callable[[Optional[str]], str]],
    ) -> None:
        """Builds the use cases.

        Args:
            publications: The records.
            yolo: The YOLO datasets.
            products: The metadata of the products.
            publishing: Publishing.
            sessions: The sessions.
            tokens: By repository, gives the saved token of an environment, or raises ``MissingCredentials``.
        """
        self._publications, self._yolo, self._products = publications, yolo, products
        self._publishing, self._sessions, self._tokens = publishing, sessions, tokens

    # ── the state, kept in the session ──

    def get(self, flow_id: str) -> dict:
        """See ``FlowsService.get``."""
        state = (self._sessions.read_manifest(flow_id) or {}).get(_KEY)
        if state is None:
            raise KeyError(f"There is no flow {flow_id!r}.")
        return state

    def _save(self, state: dict) -> None:
        """Writes the state in its session, over what the other modules wrote there.

        Args:
            state: The flow.
        """
        manifest = self._sessions.read_manifest(state["flow_id"]) or {}
        self._sessions.write_manifest(state["flow_id"], {**manifest, _KEY: state})

    def open(
        self, record_id: str, *, path: Optional[str] = None, version: Optional[str] = None,
        resolved: Optional[dict[str, str]] = None, flow_id: Optional[str] = None,
    ) -> dict:
        """See ``FlowsService.open``."""
        record = self._publications.get_record(record_id)
        why = rules.why_it_cannot_repeat(record)
        if why:
            raise NotPrepared(why)
        if flow_id:
            self.get(flow_id)  # only a flow is set up again, never any session
            self._sessions.claim(flow_id)()  # refused while it runs
        flow_id = flow_id or self._sessions.new_task_id()
        state = rules.new_state(flow_id, record, path=path, version=version, resolved=resolved or {})
        self._save(state)
        return state

    # ── running ──

    def run(self, flow_id: str) -> None:
        """See ``FlowsService.run``."""
        release = self._sessions.claim(flow_id)
        try:
            state = self.get(flow_id)
            record = self._publications.get_record(state["record_id"])
            context: dict[str, Any] = {}
            for name in rules.STEPS:
                state["steps"][name] = {"status": rules.RUNNING, "message": ""}
                self._save(state)
                try:
                    status, message, detail = getattr(self, f"_{name}")(state, record, context)
                except Exception as exc:
                    logger.warning("The flow stopped at %s", name, exc_info=True)
                    state["steps"][name] = {"status": rules.FAILED, "message": str(exc)}
                    break
                state["steps"][name] = {"status": status, "message": message, **detail}
                if status in (rules.FAILED, rules.WAITING):
                    break
            state["running"] = False
            state["ready"] = rules.is_ready(state)
            self._save(state)
        finally:
            release()

    def _source(self, state: dict, record: dict, context: dict) -> tuple[str, str, dict]:
        """Reads the folder.

        Args:
            state: The flow.
            record: The record.
            context: What the steps hand on.

        Returns:
            Status, message and detail.
        """
        found = self._yolo.resolve_local_source(state["path"], task_id=state["flow_id"])
        if found["status"] != "valid":
            return rules.FAILED, found["error"] or "That folder does not hold a YOLO dataset.", {}
        state["input_dir"] = found["workingDir"]
        return rules.OK, state["path"], {}

    def _checks(self, state: dict, record: dict, context: dict) -> tuple[str, str, dict]:
        """Runs the checks chosen the last time.

        Args:
            state: The flow.
            record: The record.
            context: What the steps hand on.

        Returns:
            Status, message and detail.
        """
        folder = Path(state["input_dir"])
        structure = self._yolo.structure_checks(folder)
        if not structure["ok"]:
            return rules.FAILED, " ".join(c["message"] for c in structure["checks"] if not c["ok"]), {}
        strictness = rules.checks_of(record["recipe"])
        done = self._yolo.run_deep_checks(folder, [check for check, level in strictness.items() if level != "skip"])
        self._publications.note_checks(state["flow_id"], strictness)
        status, message = rules.checks_outcome(done["results"], strictness)
        return status, message, {"report_id": done["report_id"]}

    def _previous(self, state: dict, record: dict, context: dict) -> tuple[str, str, dict]:
        """Finds what was published the last time.

        Args:
            state: The flow.
            record: The record.
            context: What the steps hand on.

        Returns:
            Status, message and detail.
        """
        known = rules.lookup_of(record)
        if known is None:
            return rules.FAILED, "The record has no identifier to look the last version up with.", {}
        found = asdict(self._publishing.find_previous_version(known[0], known[1]))  # type: ignore[arg-type]
        recorded = record["versions"][-1].get("version")
        state["previous_version"] = found.get("version") or recorded
        context["found"] = found
        return rules.OK, f"Version {state['previous_version'] or '(none)'} found.", {}

    def _metadata(self, state: dict, record: dict, context: dict) -> tuple[str, str, dict]:
        """Puts the user's changes over data.yaml, sets the version and writes the metadata.

        Args:
            state: The flow.
            record: The record.
            context: What the steps hand on.

        Returns:
            Status, message and detail.
        """
        folder = Path(state["input_dir"])
        current = self._yolo.read_data_yaml_fields(folder)
        applied = self._publications.apply_changes(record["id"], "data_yaml", current)
        open_conflicts = [c for c in applied["conflicts"] if c["field"] not in state["resolved"]]
        if open_conflicts:
            return (
                rules.WAITING, "The source changed what you had edited: choose which to keep.", {"conflicts": open_conflicts},
            )
        version = rules.version_to_publish(state["asked_version"], current.get("version"), state["previous_version"])
        state["version"] = version
        if not rules.is_newer(version, state["previous_version"]):
            return rules.WAITING, f"Give a version newer than {state['previous_version'] or 'none'}.", {}
        values = rules.data_yaml_values(current, applied["values"], state["resolved"])
        missing = [name for name in ("title", "description") if not values.get(name)]
        if missing:
            return rules.FAILED, f"data.yaml has no {' nor '.join(missing)}: complete it with the assistant.", {}
        self._publications.note_source_values(state["flow_id"], "data_yaml", current)
        self._yolo.update_data_yaml(folder, {**values, "version": version})
        self._products.generate("yolo", folder)
        self._sessions.write_preprocessing_phase(state["flow_id"], status="done", error=None, choices={})
        self._publications.link_session(state["flow_id"], record["id"])
        state["comparison"] = self._publications.compare(record["id"], folder)
        return rules.OK, f"Version {version}, with your earlier changes.", {}

    def _destinations(self, state: dict, record: dict, context: dict) -> tuple[str, str, dict]:
        """Says where it will be published and which tokens are missing.

        Args:
            state: The flow.
            record: The record.
            context: What the steps hand on.

        Returns:
            Status, message and detail.
        """
        configs, problems, notes = rules.destinations(record, context["found"])
        if problems:
            return rules.FAILED, " ".join(problems), {}
        state["targets"] = [{"repo": c["repo"], "environment": c.get("environment")} for c in configs]
        state["configs"] = configs
        needs = []
        for cfg in configs:
            resolve = self._tokens.get(cfg["repo"])
            if resolve is None:
                continue
            try:
                resolve(cfg.get("environment"))
            except MissingCredentials:
                needs.append(cfg["repo"])
        state["needs_token"] = needs
        if needs:
            return rules.WAITING, f"No saved token for {', '.join(needs)}: give it when you confirm.", {}
        return (rules.WARNING if notes else rules.OK), " ".join(notes) or "Ready.", {}

    # ── publishing ──

    def confirm(self, flow_id: str, *, tokens: Optional[dict[str, str]] = None, dry_run: bool = False) -> str:
        """See ``FlowsService.confirm``."""
        state = self.get(flow_id)
        if state["running"] or not state["ready"]:
            raise NotPrepared("The flow is not ready to publish: see its steps.")
        record = self._publications.get_record(state["record_id"])
        given = tokens or {}
        configs = [{**cfg, "token": given.get(cfg["repo"]) or None} for cfg in state["configs"]]
        folder = Path(state["input_dir"])
        repos = self._publishing.prepare_repos(
            configs, version=state["version"], timeout=rules.IMAGE_TIMEOUT, dry_run=dry_run, input_dir=folder,
        )
        return self._publishing.start(
            input_dir=folder, repos=repos, primary_doi_source=record["recipe"].get("primary_doi_source"),
            dry_run=dry_run, task_id=flow_id,
        )

    def cancel(self, flow_id: str) -> None:
        """See ``FlowsService.cancel``."""
        manifest = self._sessions.read_manifest(flow_id) or {}
        if _KEY in manifest and manifest.get("phase") != "publishing":
            self._sessions.discard_session(flow_id)
