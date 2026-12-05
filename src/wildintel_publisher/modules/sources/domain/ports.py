"""The contracts of the sources — Trapper, Agouti, an archive or a folder with a Camtrap DP, and a git repository — and what
they need."""
from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class License:
    id: str | None
    name: str | None
    url: str | None


@dataclass(frozen=True)
class FetchDefaults:
    """What the settings say a fetch from Trapper writes, and how it retries."""
    title: str | None
    description: str | None
    license: License
    retry_attempts: int
    retry_wait_seconds: float


class TrapperService(ABC):
    @abstractmethod
    def connection_defaults(self) -> dict:
        """The saved connection; of the password, only whether it is there."""

    @abstractmethod
    def resolve_credentials(self, url: str | None, username: str | None, password: str | None) -> tuple[str, str, str]:
        """Fills the blanks from the settings. Raises ValueError naming what is still missing."""

    @abstractmethod
    def save_credentials(self, url: str, username: str, password: str) -> None:
        """Saves a connection that has worked."""

    @abstractmethod
    def test_connection(self, url: str, username: str, password: str) -> dict:
        """{"ok": True, "research_projects_count"}. The client's own errors pass through."""

    @abstractmethod
    def check_project(self, *, trapper_url: str, trapper_user: str, trapper_password: str, project_id: int) -> Any:
        """The classification project, if it can be reached. Raises RuntimeError saying why not."""

    @abstractmethod
    def list_research_projects(self, url: str, username: str, password: str) -> list[dict]: ...

    @abstractmethod
    def list_classification_projects(self, url: str, username: str, password: str, research_project_pk: int) -> list[dict]: ...

    @abstractmethod
    def list_deployments(self, url: str, username: str, password: str, classification_project_pk: int) -> list[dict]: ...

    @abstractmethod
    def fetch_package(
        self, *, trapper_url: str, trapper_user: str, trapper_password: str, project_id: int, deployment_id: str,
        output_dir: Path, clear_cache: bool = False, timeout: int = 300, title: Optional[str] = None,
        description: Optional[str] = None, version: Optional[str] = None, license_id: Optional[str] = None,
        license_name: Optional[str] = None, license_url: Optional[str] = None, include_events: bool = True,
        retry_attempts: int = 3, retry_wait_seconds: float = 2.0,
    ) -> Path:
        """Generates (or reuses) the package of a classification project, downloads and extracts it."""

    @abstractmethod
    def start_download(
        self, *, url: str, username: str, password: str, project_id: int, deployment_id: str, clear_cache: bool = False,
        include_events: bool = True,
    ) -> str:
        """`fetch_package` in the background, in a new session; returns its id. Needs a running event loop."""

    @abstractmethod
    def resume_download(self, task_id: str, *, username: str, password: str) -> str:
        """Repeats an interrupted download. Raises RuntimeError if the session is not one."""

    @abstractmethod
    def download_status(self, task_id: str) -> dict[str, Any] | None: ...


@dataclass(frozen=True)
class AgoutiConnection:
    base_url: str
    api_key: str | None


@dataclass(frozen=True)
class AgoutiExport:
    """An export of a project, as Agouti says it. It is ready once `completed`, and lost once `error` says why."""
    id: str
    completed: bool
    error: str | None = None


class AgoutiService(ABC):
    @abstractmethod
    def connection_defaults(self) -> dict:
        """{"base_url", "has_api_key"}: of the key, only whether there is one."""

    @abstractmethod
    def resolve_connection(self, base_url: str | None, api_key: str | None) -> AgoutiConnection:
        """Fills the blanks from the settings. The saved key is only used with the saved address.

        Raises:
            MissingCredentials: there is no key to use.
        """

    @abstractmethod
    def save_connection(self, connection: AgoutiConnection) -> None:
        """Saves a connection that has worked."""

    @abstractmethod
    def list_projects(self, connection: AgoutiConnection) -> list[dict]:
        """The projects of the key's user, as {"id", "name"}."""

    @abstractmethod
    def fetch_package(
        self, connection: AgoutiConnection, project_id: str, output_dir: Path, *, clear_cache: bool = False,
    ) -> Path:
        """Asks Agouti for the Camtrap DP export of a whole project, waits for it, and keeps it extracted and validated in
        output_dir/agouti-<project>. A package already there is returned without touching the network, unless
        `clear_cache`; an export Agouti is still preparing is waited for instead of asking for another.

        Raises:
            RuntimeError: Agouti could not be reached or could not make the export, it took too long, or the package is
                not a valid Camtrap DP.
        """

    @abstractmethod
    def start_download(self, connection: AgoutiConnection, project_id: str, *, clear_cache: bool = False) -> str:
        """`fetch_package` in the background, in a new session; returns its id. Needs a running event loop."""

    @abstractmethod
    def resume_download(self, task_id: str, connection: AgoutiConnection) -> str:
        """Repeats an interrupted download. Raises RuntimeError if the session is not one."""

    @abstractmethod
    def download_status(self, task_id: str) -> dict[str, Any] | None: ...


class AgoutiGateway(ABC):
    """Agouti's API. Every operation raises RuntimeError saying why it could not."""

    @abstractmethod
    def projects(self, connection: AgoutiConnection) -> list[dict]: ...

    @abstractmethod
    def exports(self, connection: AgoutiConnection, project_id: str) -> list[AgoutiExport]: ...

    @abstractmethod
    def create_export(self, connection: AgoutiConnection, project_id: str) -> AgoutiExport: ...

    @abstractmethod
    def export(self, connection: AgoutiConnection, project_id: str, export_id: str) -> AgoutiExport: ...

    @abstractmethod
    def download(self, connection: AgoutiConnection, project_id: str, export_id: str, target: Path) -> bool:
        """Writes the zip of an export to `target`; False if Agouti has nothing to give yet."""


class AgoutiConfig(ABC):
    @abstractmethod
    def connection(self) -> AgoutiConnection:
        """The saved address and key."""

    @abstractmethod
    def environment_key(self) -> str | None: ...

    @abstractmethod
    def save_connection(self, connection: AgoutiConnection) -> None: ...

    @abstractmethod
    def export_timeout_seconds(self) -> float: ...


class CamtrapSourceService(ABC):
    @abstractmethod
    def fetch_archive(self, url: str, output_dir: Path, *, clear_cache: bool = False, timeout: int = 300) -> Path:
        """Downloads a zip with a Camtrap DP, validates it and keeps it extracted."""

    @abstractmethod
    def copy_local_source(self, source_dir: Path, output_dir: Path, *, use_hash_subdir: bool = True) -> Path:
        """A validated working copy of the core files of a folder, which is never touched."""

    @abstractmethod
    def start_fetch(self, url: str, *, clear_cache: bool = False) -> str:
        """`fetch_archive` in the background, in a new session; returns its id. Needs a running event loop."""

    @abstractmethod
    def resume_fetch(self, task_id: str) -> str:
        """Repeats an interrupted fetch. Raises RuntimeError if the session is not one."""

    @abstractmethod
    def fetch_status(self, task_id: str) -> dict[str, Any] | None: ...

    @abstractmethod
    def resolve_local_source(self, path: str, *, task_id: str | None = None) -> dict[str, Any]:
        """`copy_local_source` in a session: {"status", "workingDir", "sourceDir", "taskId", "error"}."""


class SoftwareSourceService(ABC):
    @abstractmethod
    def clone(self, url: str, output_dir: Path, *, clear_cache: bool = False) -> Path:
        """A shallow clone in output_dir/<repository>; one already there is reused unless `clear_cache`."""

    @abstractmethod
    def start_clone(self, url: str, *, clear_cache: bool = False) -> str:
        """`clone` in the background, in a new session; returns its id. Needs a running event loop."""

    @abstractmethod
    def resume_clone(self, task_id: str) -> str:
        """Repeats an interrupted clone. Raises RuntimeError if the session is not one."""

    @abstractmethod
    def clone_status(self, task_id: str) -> dict[str, Any] | None: ...


class TrapperGateway(ABC):
    @abstractmethod
    def count_research_projects(self, url: str, username: str, password: str) -> int: ...

    @abstractmethod
    def research_projects(self, url: str, username: str, password: str) -> list[dict]: ...

    @abstractmethod
    def classification_projects(self, url: str, username: str, password: str, research_project_pk: int) -> list[dict]: ...

    @abstractmethod
    def deployments(self, url: str, username: str, password: str, classification_project_pk: int) -> list[dict]: ...

    @abstractmethod
    def project(self, url: str, username: str, password: str, project_id: int) -> Any: ...

    @abstractmethod
    def package(
        self, url: str, username: str, password: str, *, project_id: int, deployment_id: str, clear_cache: bool,
        timeout: int, options: dict, retry_attempts: int, retry_wait_seconds: float, say: Callable[[str], None],
    ) -> bytes:
        """The zip of the package. Raises RuntimeError."""


class SourceFiles(ABC):
    @abstractmethod
    def has_content(self, directory: Path) -> bool: ...

    @abstractmethod
    def is_directory(self, path: Path) -> bool: ...

    @abstractmethod
    def remove(self, directory: Path) -> None:
        """Removes a folder if it is there."""

    @abstractmethod
    def identity(self, path: Path) -> str:
        """A short name for a folder, the same for the same folder."""

    @abstractmethod
    def extract(self, content: bytes, destination: Path, zip_name: str) -> None:
        """Keeps the zip in `destination` and extracts it there."""

    @abstractmethod
    def extracted(self, archive: Path) -> AbstractContextManager[Path]:
        """A temporary folder with the zip file `archive` extracted. Raises RuntimeError if it is not a zip."""

    @abstractmethod
    def scratch(self) -> AbstractContextManager[Path]:
        """An empty temporary folder, removed afterwards."""

    @abstractmethod
    def downloaded_archive(self, url: str, timeout: int) -> AbstractContextManager[Path]:
        """A temporary folder with the zip at `url` extracted. Raises RuntimeError."""

    @abstractmethod
    def move(self, source: Path, destination: Path) -> None:
        """Moves a folder to `destination`, replacing it."""


class GitRepositories(ABC):
    @abstractmethod
    def clone(self, url: str, destination: Path) -> None:
        """Shallow clone. Raises RuntimeError."""


class TrapperConfig(ABC):
    @abstractmethod
    def connection(self) -> tuple[str | None, str | None, str | None]:
        """The saved url, user and password."""

    @abstractmethod
    def save_connection(self, url: str, username: str, password: str) -> None: ...

    @abstractmethod
    def fetch_defaults(self) -> FetchDefaults: ...


LicenseSetting = Callable[[], License]
