"""The contract of the flows (FlowsService)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Optional
from wildintel_publisher.shared.documents import Document


class FlowsService(ABC):
    """All that the module of the flows offers. A flow is told by the id of its session."""

    @abstractmethod
    def open(
        self, record_id: str, *, path: Optional[str] = None, version: Optional[str] = None,
        resolved: Optional[dict[str, str]] = None, flow_id: Optional[str] = None,
    ) -> Document:
        """Sets up a flow that repeats a record, without running it.

        Args:
            record_id: The record.
            path: The folder to read, if it is not the recorded one.
            version: The version to publish; proposed if not given.
            resolved: ``mine`` or ``source`` by field in conflict.
            flow_id: To set up again a flow after what stopped it, in the same session.

        Returns:
            The state (see ``domain.flow``).

        Raises:
            KeyError: there is no such record.
            NotPrepared: the record does not have what a flow needs.
            AlreadyRunning: that flow is going.
        """

    @abstractmethod
    def run(self, flow_id: str) -> None:
        """Goes through the steps before publishing, until one stops it or all pass. How each went is in the state.

        Args:
            flow_id: The flow.
        """

    @abstractmethod
    def get(self, flow_id: str) -> Document:
        """Where a flow stands.

        Args:
            flow_id: The flow.

        Returns:
            Its state.

        Raises:
            KeyError: there is none.
        """

    @abstractmethod
    def confirm(self, flow_id: str, *, tokens: Optional[dict[str, str]] = None, dry_run: bool = False) -> str:
        """Publishes what a flow prepared. It needs a running event loop.

        Args:
            flow_id: The flow.
            tokens: Those that are not saved, by repository.
            dry_run: Whether nothing is published.

        Returns:
            The id of the publication, to follow it.

        Raises:
            KeyError: there is no such flow.
            NotPrepared: a step has not passed.
            MissingCredentials: a repository has no token.
        """

    @abstractmethod
    def cancel(self, flow_id: str) -> None:
        """Forgets a flow that has not published. One that has is left to be resumed or discarded as any publication.

        Args:
            flow_id: The flow; nothing happens if there is none.
        """
