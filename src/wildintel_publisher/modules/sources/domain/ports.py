"""The contracts of the sources — Trapper, Agouti, an archive or a folder with a Camtrap DP, and a git repository — and what
they need."""
from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Optional
from wildintel_publisher.shared.documents import Document


@dataclass(frozen=True)
class License:
    """The licence of a dataset, any part of it unknown.

    Attributes:
        id: Its identifier, such as ``CC-BY-NC-4.0``.
        name: Its full name.
        url: Where it is read.
    """
    id: str | None
    name: str | None
    url: str | None


@dataclass(frozen=True)
class FetchDefaults:
    """What the settings say a fetch from Trapper writes, and how it retries.

    Attributes:
        title: The title of the dataset.
        description: Its description.
        license: The licence that replaces one left as private.
        retry_attempts: How many times each call is tried in all.
        retry_wait_seconds: The base wait between tries, which doubles.
    """
    title: str | None
    description: str | None
    license: License
    retry_attempts: int
    retry_wait_seconds: float


class TrapperService(ABC):
    """All that Trapper offers as a source of a Camtrap DP."""
    @abstractmethod
    def connection_defaults(self) -> Document:
        """The saved connection, without its password.

        Returns:
            ``{"base_url", "user_name", "has_password"}``.
        """

    @abstractmethod
    def resolve_credentials(self, url: str | None, username: str | None, password: str | None) -> tuple[str, str, str]:
        """Fills the blanks of a connection from the settings.

        Args:
            url: Address of Trapper.
            username: The user.
            password: Its password.

        Returns:
            The address, user and password, none blank.

        Raises:
            MissingCredentials: naming what is still missing.
        """

    @abstractmethod
    def save_credentials(self, url: str, username: str, password: str) -> None:
        """Saves a connection that has worked.

        Args:
            url: Address of Trapper.
            username: The user.
            password: Its password.
        """

    @abstractmethod
    def test_connection(self, url: str, username: str, password: str) -> Document:
        """Checks that a connection works.

        Args:
            url: Address of Trapper.
            username: The user.
            password: Its password.

        Returns:
            ``{"ok": True, "research_projects_count"}``.

        Raises:
            BadCredentials: Trapper refused the user or the password.
            SourceError: Trapper could not answer; ``SourceForbidden``, ``SourceNotFound``,
                ``SourceUnreachable`` and ``SourceTimeout`` say why.
        """

    @abstractmethod
    def check_project(self, *, trapper_url: str, trapper_user: str, trapper_password: str, project_id: int) -> Any:
        """Checks that a classification project can be reached.

        Args:
            trapper_url: Address of Trapper.
            trapper_user: The user.
            trapper_password: Its password.
            project_id: The project.

        Returns:
            The project, as the client of Trapper gives it.

        Raises:
            SourceError: saying why it can't.
        """

    @abstractmethod
    def list_research_projects(self, url: str, username: str, password: str) -> list[Document]:
        """The research projects the user can see.

        Args:
            url: Address of Trapper.
            username: The user.
            password: Its password.

        Returns:
            ``{"pk", "name", "acronym"}`` each.

        Raises:
            BadCredentials: Trapper refused the user or the password.
            SourceError: Trapper could not answer; ``SourceForbidden``, ``SourceNotFound``,
                ``SourceUnreachable`` and ``SourceTimeout`` say why.
        """

    @abstractmethod
    def list_classification_projects(self, url: str, username: str, password: str, research_project_pk: int) -> list[Document]:
        """The classification projects of a research project.

        Args:
            url: Address of Trapper.
            username: The user.
            password: Its password.
            research_project_pk: The research project.

        Returns:
            ``{"pk", "name", "is_active"}`` each.

        Raises:
            BadCredentials: Trapper refused the user or the password.
            SourceError: Trapper could not answer; ``SourceForbidden``, ``SourceNotFound``,
                ``SourceUnreachable`` and ``SourceTimeout`` say why.
        """

    @abstractmethod
    def list_deployments(self, url: str, username: str, password: str, classification_project_pk: int) -> list[Document]:
        """The deployments of a classification project.

        Args:
            url: Address of Trapper.
            username: The user.
            password: Its password.
            classification_project_pk: The classification project.

        Returns:
            ``{"pk", "deployment_id", "location_id"}`` each; ``deployment_id`` is the one a download takes.

        Raises:
            BadCredentials: Trapper refused the user or the password.
            SourceError: Trapper could not answer; ``SourceForbidden``, ``SourceNotFound``,
                ``SourceUnreachable`` and ``SourceTimeout`` say why.
        """

    @abstractmethod
    def fetch_package(
        self, *, trapper_url: str, trapper_user: str, trapper_password: str, project_id: int, deployment_id: str,
        output_dir: Path, clear_cache: bool = False, timeout: int = 300, title: Optional[str] = None,
        description: Optional[str] = None, version: Optional[str] = None, license_id: Optional[str] = None,
        license_name: Optional[str] = None, license_url: Optional[str] = None, include_events: bool = True,
        retry_attempts: int = 3, retry_wait_seconds: float = 2.0,
    ) -> Path:
        """Generates (or reuses) the package of a classification project, downloads and extracts it.

        A package already there is returned without touching the network, unless ``clear_cache``.

        Args:
            trapper_url: Address of Trapper.
            trapper_user: The user.
            trapper_password: Its password.
            project_id: The classification project.
            deployment_id: Limits the package to it, by partial match on the text of the deployment (``r0007-dona_0018``); one text, not a list.
            output_dir: Where the folder of the package goes.
            clear_cache: Generate and download it anew.
            timeout: Seconds to wait for each call; generating takes long on large projects.
            title: Written by Trapper in ``datapackage.json``.
            description: Likewise.
            version: Likewise.
            license_id: Replaces the licences Trapper left as private; none replaced if blank.
            license_name: Its name.
            license_url: Its address.
            include_events: Event-level observations too.
            retry_attempts: Tries in all of a call that times out or can't connect.
            retry_wait_seconds: Base wait between tries.

        Returns:
            The folder with the extracted package and its zip, one per project, deployment and events.

        Raises:
            SourceError: Trapper could not generate the package, it took too long, or the server can't be reached.
        """

    @abstractmethod
    def start_download(
        self, *, url: str, username: str, password: str, project_id: int, deployment_id: str, clear_cache: bool = False,
        include_events: bool = True,
    ) -> str:
        """``fetch_package`` in the background, in a new session. It needs a running event loop.

        Args:
            url: Address of Trapper.
            username: The user.
            password: Its password, never kept.
            project_id: The classification project.
            deployment_id: See ``fetch_package``.
            clear_cache: Download it anew.
            include_events: Event-level observations too.

        Returns:
            The id of the session.
        """

    @abstractmethod
    def resume_download(self, task_id: str, *, username: str, password: str) -> str:
        """Repeats an interrupted download, with the credentials given again.

        Args:
            task_id: The session.
            username: The user.
            password: Its password.

        Returns:
            The id of the same session.

        Raises:
            AlreadyRunning: it is running.
            NotPrepared: if the session is not an interrupted one of this source.
        """

    @abstractmethod
    def download_status(self, task_id: str) -> Document | None:
        """How a download goes.

        Args:
            task_id: The session.

        Returns:
            Its ``status`` (``"running"``, ``"done"`` or ``"error"``), ``path`` and ``error``; None if the task is not known to this process.
        """


@dataclass(frozen=True)
class AgoutiConnection:
    """Where Agouti is and with which key.

    Attributes:
        base_url: Address of its API.
        api_key: The key, or None.
    """
    base_url: str
    api_key: str | None


@dataclass(frozen=True)
class AgoutiExport:
    """An export of a project, as Agouti says it.

    Attributes:
        id: Its id.
        completed: Whether it is ready.
        error: Why it was lost, or None.
    """
    id: str
    completed: bool
    error: str | None = None


class AgoutiService(ABC):
    """All that Agouti offers as a source of a Camtrap DP."""
    @abstractmethod
    def connection_defaults(self) -> Document:
        """The saved connection, without its key.

        Returns:
            ``{"base_url", "has_api_key"}``.
        """

    @abstractmethod
    def resolve_connection(self, base_url: str | None, api_key: str | None) -> AgoutiConnection:
        """Fills the blanks of a connection from the settings. The saved key is only used with the saved address.

        Args:
            base_url: Address, or None.
            api_key: Key, or None.

        Returns:
            The connection.

        Raises:
            MissingCredentials: there is no key to use.
        """

    @abstractmethod
    def save_connection(self, connection: AgoutiConnection) -> None:
        """Saves a connection that has worked.

        Args:
            connection: Where and with which key.
        """

    @abstractmethod
    def list_projects(self, connection: AgoutiConnection) -> list[Document]:
        """The projects of the key's user.

        Args:
            connection: Where and with which key.

        Returns:
            ``{"id", "name"}`` each.

        Raises:
            BadCredentials: Agouti refused the key.
            SourceError: it could not be reached, or answered something else.
        """

    @abstractmethod
    def fetch_package(
        self, connection: AgoutiConnection, project_id: str, output_dir: Path, *, clear_cache: bool = False,
    ) -> Path:
        """Asks Agouti for the Camtrap DP export of a whole project, waits for it, and keeps it extracted and validated.

        A package already there is returned without touching the network, unless ``clear_cache``; an export Agouti is still preparing
        is waited for instead of asking for another.

        Args:
            connection: Where and with which key.
            project_id: The project.
            output_dir: Where the folder of the package goes.
            clear_cache: Fetch it anew.

        Returns:
            ``output_dir/agouti-<project>``.

        Raises:
            BadCredentials: Agouti refused the key.
            SourceError: Agouti could not be reached or could not make the export, or it took too long.
            InvalidProduct: what it gave is not a valid Camtrap DP.
        """

    @abstractmethod
    def start_download(self, connection: AgoutiConnection, project_id: str, *, clear_cache: bool = False) -> str:
        """``fetch_package`` in the background, in a new session. It needs a running event loop.

        Args:
            connection: Where and with which key.
            project_id: The project.
            clear_cache: Fetch it anew.

        Returns:
            The id of the session.
        """

    @abstractmethod
    def resume_download(self, task_id: str, connection: AgoutiConnection) -> str:
        """Repeats an interrupted download.

        Args:
            task_id: The session.
            connection: Where and with which key.

        Returns:
            The id of the same session.

        Raises:
            AlreadyRunning: it is running.
            NotPrepared: if the session is not an interrupted one of this source.
        """

    @abstractmethod
    def download_status(self, task_id: str) -> Document | None:
        """How a download goes.

        Args:
            task_id: The session.

        Returns:
            Its ``status`` (``"running"``, ``"done"`` or ``"error"``), ``path`` and ``error``; None if the task is not known to this process.
        """


class AgoutiGateway(ABC):
    """Agouti's API. Every operation raises ``BadCredentials`` or ``SourceError`` saying why it could not."""

    @abstractmethod
    def projects(self, connection: AgoutiConnection) -> list[Document]:
        """The projects of the key's user.

        Args:
            connection: Where and with which key.

        Returns:
            ``{"id", "name"}`` each.
        """

    @abstractmethod
    def exports(self, connection: AgoutiConnection, project_id: str) -> list[AgoutiExport]:
        """The exports of a project.

        Args:
            connection: Where and with which key.
            project_id: The project.

        Returns:
            Them.
        """

    @abstractmethod
    def create_export(self, connection: AgoutiConnection, project_id: str) -> AgoutiExport:
        """Asks for a new export.

        Args:
            connection: Where and with which key.
            project_id: The project.

        Returns:
            The export, not ready yet.
        """

    @abstractmethod
    def export(self, connection: AgoutiConnection, project_id: str, export_id: str) -> AgoutiExport:
        """An export as it is now.

        Args:
            connection: Where and with which key.
            project_id: The project.
            export_id: The export.

        Returns:
            It.
        """

    @abstractmethod
    def download(self, connection: AgoutiConnection, project_id: str, export_id: str, target: Path) -> bool:
        """Writes the zip of an export.

        Args:
            connection: Where and with which key.
            project_id: The project.
            export_id: The export.
            target: The file to write.

        Returns:
            False if Agouti has nothing to give yet.
        """


class AgoutiConfig(ABC):
    """What the settings say about Agouti."""
    @abstractmethod
    def connection(self) -> AgoutiConnection:
        """The saved address and key.

        Returns:
            Them.
        """

    @abstractmethod
    def environment_key(self) -> str | None:
        """The key of the environment.

        Returns:
            It, or None.
        """

    @abstractmethod
    def save_connection(self, connection: AgoutiConnection) -> None:
        """Saves a connection; a key of the environment is not written.

        Args:
            connection: Where and with which key.
        """

    @abstractmethod
    def export_timeout_seconds(self) -> float:
        """How long to wait for an export.

        Returns:
            Seconds.
        """


class CamtrapSourceService(ABC):
    """A Camtrap DP from a public URL or from a folder."""
    @abstractmethod
    def fetch_archive(self, url: str, output_dir: Path, *, clear_cache: bool = False, timeout: int = 300) -> Path:
        """Downloads a zip with a Camtrap DP, validates it and keeps it extracted.

        What is already there is reused unless ``clear_cache``. It is kept extracted, so that the URL can then serve as the archive URL
        of GBIF.

        Args:
            url: A public http(s) address of the zip.
            output_dir: Where the folder of the package goes.
            clear_cache: Download it anew.
            timeout: Seconds to wait.

        Returns:
            ``output_dir/<name of the zip>``.

        Raises:
            InvalidRequest: the address is not http(s).
            SourceError: it can't be downloaded.
            InvalidProduct: it is not a zip, or not a valid Camtrap DP.
        """

    @abstractmethod
    def copy_local_source(self, source_dir: Path, output_dir: Path, *, use_hash_subdir: bool = True) -> Path:
        """A validated working copy of the core files of a folder, which is never touched.

        Only ``datapackage.json`` and the tables are copied: media with relative paths stay in the folder, read from there when they are
        needed. It is copied anew each time.

        Args:
            source_dir: The folder.
            output_dir: Where the copy goes.
            use_hash_subdir: A subfolder per source, for an ``output_dir`` shared by several; a session's own does not need it.

        Returns:
            The folder of the copy.

        Raises:
            InvalidRequest: ``source_dir`` is not a folder.
            InvalidProduct: the copy does not pass validation.
        """

    @abstractmethod
    def start_fetch(self, url: str, *, clear_cache: bool = False) -> str:
        """``fetch_archive`` in the background, in a new session. It needs a running event loop.

        Args:
            url: Address of the zip.
            clear_cache: Download it anew.

        Returns:
            The id of the session.
        """

    @abstractmethod
    def resume_fetch(self, task_id: str) -> str:
        """Repeats an interrupted fetch.

        Args:
            task_id: The session.

        Returns:
            The id of the same session.

        Raises:
            AlreadyRunning: it is running.
            NotPrepared: if the session is not an interrupted one of this source.
        """

    @abstractmethod
    def fetch_status(self, task_id: str) -> Document | None:
        """How a fetch goes.

        Args:
            task_id: The session.

        Returns:
            Its ``status`` (``"running"``, ``"done"`` or ``"error"``), ``path`` and ``error``; None if the task is not known to this process.
        """

    @abstractmethod
    def resolve_local_source(self, path: str, *, task_id: str | None = None) -> Document:
        """``copy_local_source`` in a session, at once.

        The first call of a form makes a session; later ones give its id back, so that one session is reused. A failure is told, not
        raised.

        Args:
            path: The folder.
            task_id: The session of the form; None for a new one.

        Returns:
            ``{"status": "valid" or "invalid", "workingDir", "sourceDir", "taskId", "error"}``.
        """


class SoftwareSourceService(ABC):
    """The source of a software product: a git repository."""
    @abstractmethod
    def clone(self, url: str, output_dir: Path, *, clear_cache: bool = False) -> Path:
        """A shallow clone of a repository; one already there is reused unless ``clear_cache``.

        Args:
            url: Address of the repository.
            output_dir: Where its folder goes.
            clear_cache: Clone it anew.

        Returns:
            ``output_dir/<repository>``.

        Raises:
            SourceError: git is not there, it took too long, or the clone failed.
        """

    @abstractmethod
    def start_clone(self, url: str, *, clear_cache: bool = False) -> str:
        """``clone`` in the background, in a new session. It needs a running event loop.

        Args:
            url: Address of the repository.
            clear_cache: Clone it anew.

        Returns:
            The id of the session.
        """

    @abstractmethod
    def resume_clone(self, task_id: str) -> str:
        """Repeats an interrupted clone.

        Args:
            task_id: The session.

        Returns:
            The id of the same session.

        Raises:
            AlreadyRunning: it is running.
            NotPrepared: if the session is not an interrupted one of this source.
        """

    @abstractmethod
    def clone_status(self, task_id: str) -> Document | None:
        """How a clone goes.

        Args:
            task_id: The session.

        Returns:
            Its ``status`` (``"running"``, ``"done"`` or ``"error"``), ``path`` and ``error``; None if the task is not known to this process.
        """


class TrapperGateway(ABC):
    """The API of Trapper, with a login for each call."""
    @abstractmethod
    def count_research_projects(self, url: str, username: str, password: str) -> int:
        """How many research projects the user can see.

        Args:
            url: Address of Trapper.
            username: The user.
            password: Its password.

        Returns:
            The number.

        Raises:
            BadCredentials: Trapper refused the user or the password.
            SourceError: Trapper could not answer; ``SourceForbidden``, ``SourceNotFound``,
                ``SourceUnreachable`` and ``SourceTimeout`` say why.
        """

    @abstractmethod
    def research_projects(self, url: str, username: str, password: str) -> list[Document]:
        """See ``TrapperService.list_research_projects``."""

    @abstractmethod
    def classification_projects(self, url: str, username: str, password: str, research_project_pk: int) -> list[Document]:
        """See ``TrapperService.list_classification_projects``."""

    @abstractmethod
    def deployments(self, url: str, username: str, password: str, classification_project_pk: int) -> list[Document]:
        """See ``TrapperService.list_deployments``."""

    @abstractmethod
    def project(self, url: str, username: str, password: str, project_id: int) -> Any:
        """See ``TrapperService.check_project``.

        Args:
            url: Address of Trapper.
            username: The user.
            password: Its password.
            project_id: The project.

        Returns:
            The project.

        Raises:
            SourceError: saying why it can't be reached.
        """

    @abstractmethod
    def package(
        self, url: str, username: str, password: str, *, project_id: int, deployment_id: str, clear_cache: bool,
        timeout: int, options: Document, retry_attempts: int, retry_wait_seconds: float, say: Callable[[str], None],
    ) -> bytes:
        """Generates (or reuses) the package of a classification project and downloads it.

        Args:
            url: Address of Trapper.
            username: The user.
            password: Its password.
            project_id: The project.
            deployment_id: See ``TrapperService.fetch_package``.
            clear_cache: Have Trapper generate it anew.
            timeout: Seconds to wait for each call.
            options: Other parameters of the package, as the API takes them.
            retry_attempts: Tries in all of a call.
            retry_wait_seconds: Base wait between tries.
            say: Tells the person how it goes.

        Returns:
            The zip.

        Raises:
            SourceError: it could not be generated or downloaded.
        """


class SourceFiles(ABC):
    """What the sources do with files."""
    @abstractmethod
    def has_content(self, directory: Path) -> bool:
        """Whether a folder is there and has something.

        Args:
            directory: The folder.

        Returns:
            True when so.
        """

    @abstractmethod
    def is_directory(self, path: Path) -> bool:
        """Whether a path is a folder.

        Args:
            path: The path.

        Returns:
            True when so.
        """

    @abstractmethod
    def remove(self, directory: Path) -> None:
        """Removes a folder if it is there.

        Args:
            directory: The folder.
        """

    @abstractmethod
    def identity(self, path: Path) -> str:
        """A short name for a folder, the same for the same folder.

        Args:
            path: The folder.

        Returns:
            The name.
        """

    @abstractmethod
    def extract(self, content: bytes, destination: Path, zip_name: str) -> None:
        """Keeps a zip in a folder and extracts it there.

        Args:
            content: The zip.
            destination: The folder.
            zip_name: The name the zip is kept with.
        """

    @abstractmethod
    def extracted(self, archive: Path) -> AbstractContextManager[Path]:
        """A temporary folder with a zip file extracted.

        Args:
            archive: The zip file.

        Returns:
            A context that gives the folder and removes it on leaving.

        Raises:
            InvalidProduct: it is not a zip.
        """

    @abstractmethod
    def scratch(self) -> AbstractContextManager[Path]:
        """An empty temporary folder.

        Returns:
            A context that gives the folder and removes it on leaving.
        """

    @abstractmethod
    def downloaded_archive(self, url: str, timeout: int) -> AbstractContextManager[Path]:
        """A temporary folder with the zip at an address extracted.

        Args:
            url: The address.
            timeout: Seconds to wait.

        Returns:
            A context that gives the folder and removes it on leaving.

        Raises:
            SourceError: it can't be downloaded.
            InvalidProduct: it is not a zip.
        """

    @abstractmethod
    def move(self, source: Path, destination: Path) -> None:
        """Moves a folder, replacing what is at the destination.

        Args:
            source: The folder.
            destination: Where to.
        """


class GitRepositories(ABC):
    """git, as the sources use it."""
    @abstractmethod
    def clone(self, url: str, destination: Path) -> None:
        """A shallow clone.

        Args:
            url: The repository.
            destination: The folder to make.

        Raises:
            SourceError: git is not there, it took too long, or the clone failed.
        """


class TrapperConfig(ABC):
    """What the settings say about Trapper."""
    @abstractmethod
    def connection(self) -> tuple[str | None, str | None, str | None]:
        """The saved connection.

        Returns:
            The address, user and password, any of them None.
        """

    @abstractmethod
    def save_connection(self, url: str, username: str, password: str) -> None:
        """Saves a connection.

        Args:
            url: Address of Trapper.
            username: The user.
            password: Its password.
        """

    @abstractmethod
    def fetch_defaults(self) -> FetchDefaults:
        """What a fetch writes and how it retries.

        Returns:
            As the settings say now.
        """


LicenseSetting = Callable[[], License]
