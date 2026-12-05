"""TrapperGateway with wildintel-trapper-sdk."""
from __future__ import annotations

from typing import Any, Callable

import httpx
import tenacity
from trapper_client import TrapperClient, err

from wildintel_publisher.modules.sources.domain.ports import TrapperGateway
from wildintel_publisher.shared.errors import SourceError

# A batch size, not a limit: where() pages as it goes.
LIST_PAGE_SIZE = 200


def _client(url: str, username: str, password: str, **options: Any) -> TrapperClient:
    """A client logged in as a user.

    Args:
        url: Address of Trapper.
        username: The user.
        password: Its password.
        **options: Passed to the client.

    Returns:
        It.
    """
    return TrapperClient(base_url=url.rstrip("/"), user_name=username, user_password=password, **options)


def _retrying(attempts: int, wait_seconds: float, retry_on) -> tenacity.Retrying:
    """Tries a call again, waiting longer each time.

    Args:
        attempts: Tries in all; at least one.
        wait_seconds: Base wait.
        retry_on: The errors that are tried again.

    Returns:
        The policy; the last error is raised as it is.
    """
    wait = max(0.0, wait_seconds)
    return tenacity.Retrying(
        stop=tenacity.stop_after_attempt(max(1, attempts)), wait=tenacity.wait_exponential(multiplier=wait, min=wait),
        retry=tenacity.retry_if_exception_type(retry_on), reraise=True,
    )


class SdkTrapperGateway(TrapperGateway):
    """``TrapperGateway`` with the SDK of Trapper."""
    def count_research_projects(self, url: str, username: str, password: str) -> int:
        """See ``TrapperGateway.count_research_projects``."""
        return _client(url, username, password).research_projects.get(page=1, page_size=1).pagination.count

    def research_projects(self, url: str, username: str, password: str) -> list[dict]:
        """See ``TrapperGateway.research_projects``."""
        found = _client(url, username, password).research_projects.where(page_size=LIST_PAGE_SIZE)
        return [{"pk": p.pk, "name": p.name, "acronym": p.acronym} for p in found]

    def classification_projects(self, url: str, username: str, password: str, research_project_pk: int) -> list[dict]:
        """See ``TrapperGateway.classification_projects``."""
        found = _client(url, username, password).classification_projects.where(
            research_project=research_project_pk, page_size=LIST_PAGE_SIZE,
        )
        return [{"pk": p.pk, "name": p.name, "is_active": p.is_active} for p in found]

    def deployments(self, url: str, username: str, password: str, classification_project_pk: int) -> list[dict]:
        """See ``TrapperGateway.deployments``."""
        found = _client(url, username, password).deployments.where(
            classification_project=classification_project_pk, page_size=LIST_PAGE_SIZE,
        )
        # `deployment_id` is the readable one a download expects; `pk` only a key for the interface.
        return [{"pk": d.pk, "deployment_id": d.deployment_id, "location_id": d.location_id} for d in found]

    def project(self, url: str, username: str, password: str, project_id: int) -> Any:
        """See ``TrapperGateway.project``."""
        client = _client(url, username, password)
        try:
            return client.classification_projects.find(pk=project_id)
        except httpx.ConnectError as exc:
            raise SourceError(f"Could not connect to {url}: {exc}") from exc
        except httpx.TimeoutException as exc:
            raise SourceError(f"Timed out connecting to {url}: {exc}") from exc
        except err.UnauthorizedError as exc:
            raise SourceError("Incorrect Trapper username or password.") from exc
        except err.ForbiddenError as exc:
            raise SourceError(f"The user does not have permission to access classification project {project_id}.") from exc
        except err.NotFoundError as exc:
            raise SourceError(f"Classification project {project_id} does not exist on {url}.") from exc
        except err.APIError as exc:
            raise SourceError(f"Trapper API error: {exc}") from exc

    def package(
        self, url: str, username: str, password: str, *, project_id: int, deployment_id: str, clear_cache: bool,
        timeout: int, options: dict, retry_attempts: int, retry_wait_seconds: float, say: Callable[[str], None],
    ) -> bytes:
        """See ``TrapperGateway.package``.

        The address of the package carries its own one-time token (``?rt=...``), so it is fetched as it is.
        """
        client = _client(url, username, password, timeout=timeout)
        say(
            "  Using Trapper's own defaults for: approved_only=True, exclude_blank=False, "
            "trapper_url_token=True, release=False, private_human=True, private_vehicle=True "
            "(not yet configurable from wildintel-publisher)."
        )
        say(f"Generating (or reusing) the Camtrap DP package for project {project_id}...")
        try:
            for attempt in _retrying(retry_attempts, retry_wait_seconds, (httpx.TimeoutException, httpx.ConnectError)):
                with attempt:
                    response = client.classification_package.get_project_package(
                        project_pk=project_id, clear_cache=clear_cache,
                        all_deployments=False, filter_deployments=deployment_id, **options,
                    )
        except httpx.TimeoutException as exc:
            raise SourceError(
                f"Timed out ({timeout}s) generating the Camtrap DP package for project "
                f"{project_id}. If the project is large, try a higher --timeout."
            ) from exc
        except httpx.ConnectError as exc:
            raise SourceError(f"Could not connect to {url}: {exc}") from exc

        if response.data is None or not response.data.package:
            message = response.data.message if response.data else "No response from the server."
            errors = response.data.errors if response.data else None
            raise SourceError(f"Could not generate the Camtrap DP package: {message}" + (f"\n{errors}" if errors else ""))

        say(response.data.message)
        say(f"Downloading from {response.data.package} ...")
        try:
            for attempt in _retrying(retry_attempts, retry_wait_seconds, httpx.TimeoutException):
                with attempt:
                    file_response = client.make_request(endpoint=response.data.package, method="GET")
        except httpx.TimeoutException as exc:
            raise SourceError(
                f"Timed out ({timeout}s) downloading the Camtrap DP package. Try a higher --timeout."
            ) from exc
        return file_response.content
