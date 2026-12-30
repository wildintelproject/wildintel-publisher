"""Hub with huggingface_hub."""
from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

import httpx
from huggingface_hub import HfApi, create_repo, hf_hub_download, snapshot_download, upload_file, whoami
from huggingface_hub.utils import EntryNotFoundError, HfHubHTTPError, RepositoryNotFoundError

from wildintel_publisher.modules.products.domain.hub import DATASET, MODEL
from wildintel_publisher.modules.repositories.hfh.domain.ports import Hub
from wildintel_publisher.shared.errors import AlreadyPublished, BadCredentials, RepositoryError


@contextmanager
def _hub_errors() -> Iterator[None]:
    """What the Hub refuses, as the errors of the app.

    Yields:
        Nothing; the body is the call.

    Raises:
        BadCredentials: The Hub answers 401 or 403.
        RepositoryError: Any other error of the Hub.
    """
    try:
        yield
    except HfHubHTTPError as exc:
        status = exc.response.status_code if exc.response is not None else None
        if status in (401, 403):
            raise BadCredentials("Incorrect or expired HuggingFace Hub token.") from exc
        raise RepositoryError(f"Hugging Face Hub returned an unexpected error: {exc}") from exc


def _refused_token(exc: RepositoryNotFoundError, token: str | None) -> None:
    """To a token that is not valid the Hub answers that the repository is not there, with 401 instead of 404.

    Args:
        exc: What it answered.
        token: The token that was sent; without one, 401 only means there is nothing public of that name.

    Raises:
        BadCredentials: The token is not valid.
    """
    if token and exc.response is not None and exc.response.status_code == 401:
        raise BadCredentials("Incorrect or expired HuggingFace Hub token.") from exc


class HuggingFaceHub(Hub):
    """``Hub`` with huggingface_hub."""
    def whoami(self, token: str) -> dict:
        """See ``Hub.whoami``."""
        with _hub_errors():
            return whoami(token=token)

    def repo_exists(self, repo_id: str, token: str | None, kind: str = DATASET) -> bool:
        """See ``Hub.repo_exists``."""
        with _hub_errors():
            try:
                HfApi(token=token).repo_info(repo_id=repo_id, repo_type=kind, token=token)
                return True
            except RepositoryNotFoundError as exc:
                _refused_token(exc, token)
                return False

    def create_repo(self, repo_id: str, token: str, *, private: bool, kind: str = DATASET) -> None:
        """See ``Hub.create_repo``."""
        with _hub_errors():
            create_repo(repo_id=repo_id, repo_type=kind, private=private, token=token, exist_ok=True)

    def tags(self, repo_id: str, token: str | None, kind: str = DATASET) -> list[str]:
        """See ``Hub.tags``."""
        with _hub_errors():
            try:
                refs = HfApi(token=token).list_repo_refs(repo_id=repo_id, repo_type=kind, token=token)
            except RepositoryNotFoundError as exc:
                _refused_token(exc, token)
                return []
        return [ref.name for ref in refs.tags]

    def datasets_of(self, token: str, owners: list[str], kind: str = DATASET) -> list[dict]:
        """See ``Hub.datasets_of``."""
        api = HfApi(token=token)
        listing = api.list_models if kind == MODEL else api.list_datasets
        with _hub_errors():
            found = [d for owner in owners for d in listing(author=owner, expand=["cardData", "lastModified"])]

        def tags(repo_id: str) -> list[str]:
            """The tags of one dataset.

            Args:
                repo_id: ``user_or_organization/dataset``.

            Returns:
                Its tags; none if they cannot be read.
            """
            try:
                return [tag.name for tag in api.list_repo_refs(repo_id, repo_type=kind).tags]
            except Exception:
                return []

        with ThreadPoolExecutor(max_workers=8) as pool:
            versions = dict(zip([d.id for d in found], pool.map(lambda d: tags(d.id), found)))
        return [
            {
                "id": d.id, "title": getattr(d.card_data, "pretty_name", None) or d.id, "tags": versions.get(d.id) or [],
                # A dataset has no publication date of its own: its last change is when its latest version went out.
                "published": modified.date().isoformat() if (modified := getattr(d, "last_modified", None)) else None,
            }
            for d in found
        ]

    def upload_export(
        self, folder: Path, repo_id: str, token: str, *, message: str, ignore: list[str], kind: str = DATASET,
    ) -> None:
        """See ``Hub.upload_export``."""
        # The client itself holds the token: when nothing has changed, huggingface_hub asks for the latest commit without
        # the one given to the call, which a private repository answers with 401.
        with _hub_errors():
            HfApi(token=token).upload_folder(
                folder_path=str(folder), repo_id=repo_id, repo_type=kind, token=token, commit_message=message,
                ignore_patterns=ignore,
                # "main", and the tag made from it, holds exactly this export: what an earlier version had and this one has
                # not is deleted in the same commit (earlier tags keep it; .gitattributes is never deleted).
                delete_patterns="*",
            )

    def create_tag(self, repo_id: str, tag: str, token: str, kind: str = DATASET) -> None:
        """See ``Hub.create_tag``."""
        try:
            HfApi(token=token).create_tag(repo_id=repo_id, tag=tag, repo_type=kind, token=token)
        except HfHubHTTPError as exc:
            status = exc.response.status_code if exc.response is not None else None
            if status == 409:
                raise AlreadyPublished(
                    f"Version '{tag}' was already published to {repo_id} (a tag with that name "
                    "already exists) — bump metadata.json's version before publishing again."
                ) from exc
            raise RepositoryError(f"Could not tag {repo_id} with version '{tag}': {exc}") from exc

    def is_private(self, repo_id: str, token: str, kind: str = DATASET) -> bool:
        """See ``Hub.is_private``."""
        api = HfApi(token=token)
        info = api.model_info if kind == MODEL else api.dataset_info
        with _hub_errors():
            return bool(info(repo_id=repo_id, token=token).private)

    def make_public(self, repo_id: str, token: str, kind: str = DATASET) -> None:
        """See ``Hub.make_public``."""
        api = HfApi(token=token)
        # huggingface_hub renamed this between versions.
        try:
            api.update_repo_settings(repo_id=repo_id, repo_type=kind, private=False, token=token)
        except (TypeError, AttributeError):
            api.update_repo_visibility(  # type: ignore[attr-defined]  # only in older versions
                repo_id=repo_id, repo_type=kind, private=False, token=token,
            )

    def is_reachable(self, url: str) -> bool:
        """See ``Hub.is_reachable``."""
        try:
            response = httpx.head(url, follow_redirects=True, timeout=15)
            if response.status_code in (403, 405):
                response = httpx.get(url, follow_redirects=True, timeout=15)
            return 200 <= response.status_code < 400
        except httpx.HTTPError:
            return False

    def snapshot(self, repo_id: str, token: str, target_dir: Path, kind: str = DATASET) -> None:
        """See ``Hub.snapshot``."""
        target_dir.mkdir(parents=True, exist_ok=True)
        with _hub_errors():
            snapshot_download(repo_id=repo_id, repo_type=kind, token=token, local_dir=str(target_dir))

    def download_file(self, repo_id: str, token: str, name: str, folder: Path, kind: str = DATASET) -> None:
        """See ``Hub.download_file``."""
        with _hub_errors():
            try:
                hf_hub_download(repo_id=repo_id, repo_type=kind, filename=name, token=token, local_dir=str(folder))
            except EntryNotFoundError:
                pass

    def upload_file(self, repo_id: str, token: str, name: str, path: Path, message: str, kind: str = DATASET) -> None:
        """See ``Hub.upload_file``."""
        with _hub_errors():
            upload_file(
                path_or_fileobj=str(path), path_in_repo=name, repo_id=repo_id, repo_type=kind, token=token,
                commit_message=message,
            )
