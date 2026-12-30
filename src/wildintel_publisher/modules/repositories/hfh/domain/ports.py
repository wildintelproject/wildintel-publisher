"""The contract of the publication on Hugging Face Hub, and what it needs."""
from __future__ import annotations

from abc import ABC, abstractmethod
from contextlib import AbstractContextManager
from pathlib import Path
from typing import Any, Callable, Optional, TypeVar

from wildintel_publisher.modules.products.domain.hub import DATASET
from wildintel_publisher.modules.products.domain.ports import CitationTexts
from wildintel_publisher.shared.documents import Document

_T = TypeVar("_T")


class HFHService(ABC):
    """The contract of the module: preparing, uploading, tagging and releasing a dataset, or a model, on Hugging Face Hub."""
    @abstractmethod
    def connection_defaults(self) -> Document:
        """The defaults of the settings; of the token, only whether it is there.

        Returns:
            ``username``, ``output_dir``, ``version``, ``timeout`` and ``has_token``.

        Example::

            hfh.connection_defaults()["has_token"]
        """

    @abstractmethod
    def resolve_token(self, token: str | None) -> str:
        """The token to use: the given one, else that of ``HF_TOKEN``, else the saved one.

        Args:
            token: The token given, if any.

        Returns:
            The token.

        Raises:
            MissingCredentials: There is none.

        Example::

            token = hfh.resolve_token(None)
        """

    @abstractmethod
    def save_config(self, repo_id: str | None, token: str | None) -> None:
        """Saves the token and the owner of a repository. The name of the dataset is each product's, so it is not saved.

        Args:
            repo_id: Its user or organization is saved, if given.
            token: Saved if given.

        Example::

            hfh.save_config("org/dataset", token)
        """

    @abstractmethod
    def test_token(
        self, token: str, repo_id: str | None = None, version: str | None = None, product_type: str | None = None,
    ) -> Document:
        """Checks a token, and warns if a version is already published. The warning is only a heads-up: the upload checks it for real.

        Args:
            token: The Hub token.
            repo_id: ``user_or_organization/dataset``.
            version: The version about to be published.
            product_type: Says whether it is a repository of datasets or of models; datasets if None.

        Returns:
            ``ok``, ``username`` and ``version_conflict``.

        Raises:
            BadCredentials: The Hub refuses the token.
            RepositoryError: The Hub fails in any other way.

        Example::

            hfh.test_token(token, "org/dataset", "1.0")
        """

    @abstractmethod
    def repo_exists(self, repo_id: str, token: str | None, product_type: str | None = None) -> bool:
        """Whether a dataset exists, as far as this token can see.

        Args:
            repo_id: ``user_or_organization/dataset``.
            token: The token; None sees only what is public.
            product_type: Says whether it is a repository of datasets or of models; datasets if None.

        Returns:
            True if it does.

        Example::

            hfh.repo_exists("org/dataset", None)
        """

    @abstractmethod
    def list_my_datasets(self, token: str, product_type: str | None = None) -> list[Document]:
        """The datasets of the user of a token and of their organizations.

        Args:
            token: The Hub token.
            product_type: Says whether it is a repository of datasets or of models; datasets if None.

        Returns:
            ``id``, ``title``, ``version`` (the highest tag) and ``published`` for each, by title.

        Example::

            hfh.list_my_datasets(token)
        """

    @abstractmethod
    def tag_exists(self, repo_id: str, tag: str, token: str, product_type: str | None = None) -> bool:
        """Whether a dataset has a tag.

        Args:
            repo_id: ``user_or_organization/dataset``.
            tag: The tag.
            token: The Hub token.
            product_type: Says whether it is a repository of datasets or of models; datasets if None.

        Returns:
            False too if the repository does not exist.

        Example::

            hfh.tag_exists("org/dataset", "1.0", token)
        """

    @abstractmethod
    def prepare(
        self, *, input_dir: Path, output_dir: Path, metadata: CitationTexts, version: str = "1.0", image_timeout: int = 60,
        overwrite: bool = False, mirror_images: bool = True, media_dir: Optional[Path] = None,
        media_cache_dir: Optional[Path] = None,
    ) -> Path:
        """Builds the export of a product: its files, README.md, CITATION.cff, LICENSE and checksums.

        Title, description, version, license, authors and homepage come from metadata.json alone.

        Args:
            input_dir: The folder of the product, with its metadata.json.
            output_dir: Where the export is built.
            metadata: The citation message and the code repository, which no product format has.
            version: The version, if metadata.json says none.
            image_timeout: Seconds to wait for each image.
            overwrite: Whether an output folder with content is replaced.
            mirror_images: Bring the images into the export and, but for YOLO, make a zip with relative paths; else the media references stay as they came. Some types are always mirrored.
            media_dir: Where the local images are, when not in ``input_dir``.
            media_cache_dir: Where downloaded images are kept to be reused.

        Returns:
            ``output_dir``.

        Raises:
            NotPrepared: There is no ``input_dir``.
            RuntimeError: There is no metadata.json, the output folder has content and ``overwrite`` is False, or the product does not validate.

        Example::

            hfh.prepare(input_dir=product, output_dir=export, metadata=settings.HFH)
        """

    @abstractmethod
    def write_readme(
        self, export_dir: Path, metadata: CitationTexts, version: str, product_type: str, *, title: str, description: str,
        license_id: str, authors: list[Document], date_released: str, mirror_images: bool = True, publisher: Document | None = None,
        copyright_holders: list[str] | None = None,
    ) -> Path:
        """Writes the dataset card of an export.

        In the APA citation the contributor with role publisher, if any, takes the place of Hugging Face, and the rights holders get a © notice.

        Args:
            export_dir: The export.
            metadata: The code repository.
            version: The version.
            product_type: The type of the product.
            title: The title of the dataset.
            description: Its description.
            license_id: Its license.
            authors: Its authors.
            date_released: ``YYYY-MM-DD``.
            mirror_images: Whether the images are in the repository.
            publisher: The publisher, if any.
            copyright_holders: The rights holders.

        Returns:
            The README.md written.

        Example::

            hfh.write_readme(export, settings.HFH, "1.0", "yolo", title=t, description=d, license_id="CC-BY-4.0", authors=a, date_released="2026-12-01")
        """

    @abstractmethod
    def upload(self, output_dir: Path, *, repo_id: str, token: str, private: bool = True, mirror_images: bool = True) -> str:
        """Uploads an export, without tagging it yet, so that the DOIs of other repositories can be written in first.

        README.md and CITATION.cff get the real repository first. Everything is uploaded but metadata.json and the record of the upload. With ``mirror_images`` the media references point to the Hub and the homepage in metadata.json is the repository. A Camtrap DP always gets camtrapdp-remote.zip, whose address (what GBIF downloads) is permanent. Calling it again is safe: it makes a new commit.

        Args:
            output_dir: The export.
            repo_id: ``user_or_organization/dataset``.
            token: The Hub token.
            private: Whether a repository that has to be created is private.
            mirror_images: As in ``prepare``.

        Returns:
            The address of the repository.

        Raises:
            InvalidRequest: ``repo_id`` has no owner.
            AlreadyPublished: The version is already tagged there.
            RepositoryError: The token is refused, or the creation or the upload fails.

        Example::

            url = hfh.upload(export, repo_id="org/dataset", token=token)
        """

    @abstractmethod
    def tag_release(self, *, repo_id: str, token: str, version: str, product_type: str | None = None) -> str:
        """Tags what was uploaded: from then on that version is closed.

        Args:
            repo_id: ``user_or_organization/dataset``.
            token: The Hub token.
            version: The tag.
            product_type: Says whether it is a repository of datasets or of models; datasets if None.

        Returns:
            The address of the repository.

        Raises:
            AlreadyPublished: The tag is already there.
            RepositoryError: It cannot be tagged.

        Example::

            hfh.tag_release(repo_id="org/dataset", token=token, version="1.0")
        """

    @abstractmethod
    def release(
        self, *, repo_id: str, token: str, dry_run: bool = False, verify_only: bool = False, product_type: str | None = None,
    ) -> bool:
        """Makes a repository public and checks, without a token, that it is.

        Args:
            repo_id: ``user_or_organization/dataset``.
            token: The Hub token.
            dry_run: Only report; change nothing.
            verify_only: Change nothing, and fail if it is not public.
            product_type: Says whether it is a repository of datasets or of models; datasets if None.

        Returns:
            Whether it can be reached without a token.

        Raises:
            RepositoryError: ``verify_only`` and it is not public.

        Example::

            hfh.release(repo_id="org/dataset", token=token)
        """

    @abstractmethod
    def copy_prepared_output(self, *, output_dir: Path, target_dir: Path) -> Path:
        """Copies what the output folder of the user gets: the files of the product with the changes of the publication, CITATION.cff, README.md and checksums. LICENSE, images and zips are left out.

        Args:
            output_dir: The export.
            target_dir: The folder of the user.

        Returns:
            ``target_dir``.

        Example::

            hfh.copy_prepared_output(output_dir=export, target_dir=out)
        """

    @abstractmethod
    def download_repo(self, *, repo_id: str, token: str, target_dir: Path, product_type: str | None = None) -> Path:
        """Downloads a whole dataset.

        Args:
            repo_id: ``user_or_organization/dataset``.
            token: The Hub token.
            target_dir: Where to.
            product_type: Says whether it is a repository of datasets or of models; datasets if None.

        Returns:
            ``target_dir``.

        Example::

            hfh.download_repo(repo_id="org/dataset", token=token, target_dir=out)
        """

    @abstractmethod
    def page_of(self, repo_id: str, token: str) -> str:
        """The address of a published repository, of datasets or of models.

        Args:
            repo_id: ``user_or_organization/name``.
            token: The Hub token.

        Returns:
            Its page.

        Raises:
            RepositoryError: A dataset and a model of that name are both published, or the Hub fails.
        """

    @abstractmethod
    def sync_in_repo(
        self, *, repo_id: str, token: str, commit_message: str, edit: Callable[[Path], Optional[_T]],
    ) -> Optional[_T]:
        """Edits the citation of a published dataset in place on the Hub, from any computer.

        CITATION.cff, README.md and checksums are downloaded to a scratch folder, edited and uploaded back. Only the lines of the changed files are replaced in the checksums.

        Args:
            repo_id: ``user_or_organization/dataset``.
            token: The Hub token.
            commit_message: The message of the commits.
            edit: Rewrites the files of the folder it is given, and returns something truthy if it changed any; otherwise nothing is uploaded.

        Returns:
            What ``edit`` returned.

        Raises:
            NotPrepared: The repository has no CITATION.cff.
            RepositoryError: A dataset and a model of that name both have one.

        Example::

            hfh.sync_in_repo(repo_id="org/dataset", token=token, commit_message="Add DOI", edit=add_doi)
        """

    @abstractmethod
    def start_publish(
        self, *, input_dir: Path, output_dir: Path | None, version: str, timeout: int, repo_id: str, private: bool, token: str,
        mirror_images: bool = True, output_mode: str = "prepared",
    ) -> str:
        """Prepares, uploads, tags and releases in the background; needs a running event loop.

        Everything is built in a scratch folder, gone at the end.

        Args:
            input_dir: The folder of the product.
            output_dir: The folder of the user; that of the settings if None.
            version: The version, if metadata.json says none.
            timeout: Seconds for each image.
            repo_id: ``user_or_organization/dataset``.
            private: Whether a new repository is private while it is uploaded; it is made public at the end.
            token: The Hub token.
            mirror_images: As in ``prepare``.
            output_mode: ``passthrough`` leaves ``input_dir`` as the folder the next repository reads from.

        Returns:
            The id of the task.

        Example::

            task_id = hfh.start_publish(input_dir=p, output_dir=None, version="1.0", timeout=60, repo_id="org/d", private=True, token=token)
        """

    @abstractmethod
    def publish_status(self, task_id: str) -> Document | None:
        """The state of a publication.

        Args:
            task_id: The task.

        Returns:
            ``status``, ``stage``, ``repo_url``, ``output_dir`` and ``error``; None for an unknown task.

        Example::

            hfh.publish_status(task_id)["stage"]
        """


class Hub(ABC):
    """Hugging Face Hub: repositories of datasets and of models, told apart by ``kind`` (``products.domain.hub``)."""

    @abstractmethod
    def whoami(self, token: str) -> Document:
        """Whose a token is.

        Args:
            token: The Hub token.

        Returns:
            ``name`` and ``orgs``, among others.

        Example::

            hub.whoami(token)
        """

    @abstractmethod
    def repo_exists(self, repo_id: str, token: str | None, kind: str = DATASET) -> bool:
        """Whether a dataset exists.

        Args:
            repo_id: ``user_or_organization/dataset``.
            token: The token, if any.
            kind: ``dataset`` or ``model``.

        Returns:
            False too if it cannot be seen.

        Example::

            hub.repo_exists("org/d", token)
        """

    @abstractmethod
    def create_repo(self, repo_id: str, token: str, *, private: bool, kind: str = DATASET) -> None:
        """Creates a dataset; nothing happens if it is there.

        Args:
            repo_id: ``user_or_organization/dataset``.
            token: The Hub token.
            private: Whether it is private.
            kind: ``dataset`` or ``model``.

        Example::

            hub.create_repo("org/d", token, private=True)
        """

    @abstractmethod
    def tags(self, repo_id: str, token: str | None, kind: str = DATASET) -> list[str]:
        """The tags of a dataset.

        Args:
            repo_id: ``user_or_organization/dataset``.
            token: The token, if any.
            kind: ``dataset`` or ``model``.

        Returns:
            Empty if the repository does not exist.

        Example::

            hub.tags("org/d", token)
        """

    @abstractmethod
    def datasets_of(self, token: str, owners: list[str], kind: str = DATASET) -> list[Document]:
        """The datasets of some owners.

        Args:
            token: The Hub token.
            owners: Users and organizations.
            kind: ``dataset`` or ``model``.

        Returns:
            ``id``, ``title``, ``tags`` and ``published`` for each.

        Example::

            hub.datasets_of(token, ["org"])
        """

    @abstractmethod
    def upload_export(
        self, folder: Path, repo_id: str, token: str, *, message: str, ignore: list[str], kind: str = DATASET,
    ) -> None:
        """One commit after which the repository holds exactly a folder.

        Args:
            folder: The folder.
            repo_id: ``user_or_organization/dataset``.
            token: The Hub token.
            message: The message of the commit.
            ignore: Files not to upload.
            kind: ``dataset`` or ``model``.

        Example::

            hub.upload_export(export, "org/d", token, message="v1", ignore=[])
        """

    @abstractmethod
    def create_tag(self, repo_id: str, tag: str, token: str, kind: str = DATASET) -> None:
        """Tags the current state of a dataset.

        Args:
            repo_id: ``user_or_organization/dataset``.
            tag: The tag.
            token: The Hub token.
            kind: ``dataset`` or ``model``.

        Raises:
            AlreadyPublished: The tag is already there.
            RepositoryError: Anything else.

        Example::

            hub.create_tag("org/d", "1.0", token)
        """

    @abstractmethod
    def is_private(self, repo_id: str, token: str, kind: str = DATASET) -> bool:
        """Whether a dataset is private.

        Args:
            repo_id: ``user_or_organization/dataset``.
            token: The Hub token.
            kind: ``dataset`` or ``model``.

        Returns:
            True if it is.

        Example::

            hub.is_private("org/d", token)
        """

    @abstractmethod
    def make_public(self, repo_id: str, token: str, kind: str = DATASET) -> None:
        """Makes a dataset public.

        Args:
            repo_id: ``user_or_organization/dataset``.
            token: The Hub token.
            kind: ``dataset`` or ``model``.

        Example::

            hub.make_public("org/d", token)
        """

    @abstractmethod
    def is_reachable(self, url: str) -> bool:
        """Whether an address answers without a token.

        Args:
            url: The address.

        Returns:
            True for a 2xx or 3xx answer.

        Example::

            hub.is_reachable(url)
        """

    @abstractmethod
    def snapshot(self, repo_id: str, token: str, target_dir: Path, kind: str = DATASET) -> None:
        """Downloads a whole dataset.

        Args:
            repo_id: ``user_or_organization/dataset``.
            token: The Hub token.
            target_dir: Where to.
            kind: ``dataset`` or ``model``.

        Example::

            hub.snapshot("org/d", token, out)
        """

    @abstractmethod
    def download_file(self, repo_id: str, token: str, name: str, folder: Path, kind: str = DATASET) -> None:
        """Downloads one file; nothing happens if the repository has no such file.

        Args:
            repo_id: ``user_or_organization/dataset``.
            token: The Hub token.
            name: The file.
            folder: Where to.
            kind: ``dataset`` or ``model``.

        Example::

            hub.download_file("org/d", token, "README.md", folder)
        """

    @abstractmethod
    def upload_file(self, repo_id: str, token: str, name: str, path: Path, message: str, kind: str = DATASET) -> None:
        """Uploads one file in a commit of its own.

        Args:
            repo_id: ``user_or_organization/dataset``.
            token: The Hub token.
            name: Its name in the repository.
            path: The file.
            message: The message of the commit.
            kind: ``dataset`` or ``model``.

        Example::

            hub.upload_file("org/d", token, "README.md", path, "Add DOI")
        """


class ExportFiles(ABC):
    """The files of an export that are Hugging Face Hub's own business."""

    @abstractmethod
    def is_directory(self, path: Path) -> bool:
        """Whether a path is a folder.

        Args:
            path: The path.

        Returns:
            True if it is.

        Example::

            files.is_directory(export)
        """

    @abstractmethod
    def is_file(self, path: Path) -> bool:
        """Whether a path is a file.

        Args:
            path: The path.

        Returns:
            True if it is.

        Example::

            files.is_file(export / "README.md")
        """

    @abstractmethod
    def set_repo_id_in_readme(self, readme: Path, placeholder: str, repo_id: str) -> None:
        """Puts the real repository in a README; nothing happens if there is none.

        Args:
            readme: The file.
            placeholder: What stands for it.
            repo_id: ``user_or_organization/dataset``.

        Example::

            files.set_repo_id_in_readme(readme, "REPLACE_WITH_HF_USER/dataset", "org/d")
        """

    @abstractmethod
    def set_url_in_citation(self, citation: Path, url: str) -> None:
        """Sets the ``url`` of a CITATION.cff; nothing happens if there is none.

        Args:
            citation: The file.
            url: The address.

        Example::

            files.set_url_in_citation(citation, url)
        """

    @abstractmethod
    def write_record(self, output_dir: Path, name: str, record: Document) -> None:
        """Writes a JSON record beside an export.

        Args:
            output_dir: The export.
            name: The name of the file.
            record: What it holds.

        Example::

            files.write_record(export, "hfh_record.json", {"version": "1.0"})
        """

    @abstractmethod
    def copy_present(self, names: list[str], source_dir: Path, target_dir: Path) -> None:
        """Copies those of some files that are there.

        Args:
            names: The files.
            source_dir: From.
            target_dir: To.

        Example::

            files.copy_present(["README.md"], export, out)
        """

    @abstractmethod
    def lines(self, path: Path) -> list[str] | None:
        """The lines of a file.

        Args:
            path: The file.

        Returns:
            The lines; None if there is no such file.

        Example::

            files.lines(sums)
        """

    @abstractmethod
    def write_lines(self, path: Path, lines: list[str]) -> None:
        """Writes a file of lines.

        Args:
            path: The file.
            lines: Its lines.

        Example::

            files.write_lines(sums, lines)
        """

    @abstractmethod
    def delete(self, path: Path) -> None:
        """Removes a file, if it is there.

        Args:
            path: The file.

        Example::

            files.delete(sums)
        """

    @abstractmethod
    def scratch_folder(self, prefix: str) -> AbstractContextManager[Path]:
        """A folder of work that is removed afterwards.

        Args:
            prefix: How its name begins.

        Returns:
            A context that gives the folder.

        Example::

            with files.scratch_folder("hfh-") as folder: ...
        """


class HFHConfig(ABC):
    """What the module takes from the settings and the environment."""
    @abstractmethod
    def username(self) -> str | None:
        """The saved user or organization.

        Returns:
            It, or None.

        Example::

            config.username()
        """

    @abstractmethod
    def saved_token(self) -> str | None:
        """The token of the settings.

        Returns:
            It, or None.

        Example::

            config.saved_token()
        """

    @abstractmethod
    def environment_token(self) -> str | None:
        """The token of ``HF_TOKEN``.

        Returns:
            It, or None.

        Example::

            config.environment_token()
        """

    @abstractmethod
    def output_dir(self) -> Path:
        """The folder of the user for what is published here.

        Returns:
            The folder.

        Example::

            config.output_dir()
        """

    @abstractmethod
    def citation_texts(self) -> CitationTexts:
        """The citation message and code repository.

        Returns:
            Them.

        Example::

            config.citation_texts()
        """

    @abstractmethod
    def save(self, username: str | None, token: str | None) -> None:
        """Saves what is given, leaving the rest of the settings.

        Args:
            username: Saved if given.
            token: Saved if given.

        Example::

            config.save("org", None)
        """
