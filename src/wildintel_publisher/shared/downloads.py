"""Saving a file a repository lists."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from urllib.parse import urlsplit

import httpx

from wildintel_publisher.shared.errors import RepositoryError


def save_download(
    url: str, target_dir: Path, name: str, *, token: str, api_url: str, check: Callable[[httpx.Response], None],
) -> None:
    """Writes into a folder a file a repository lists, as it arrives: it may be bigger than the memory.

    Args:
        url: Where the file is.
        target_dir: The folder.
        name: The name the repository gives it, which is not to be trusted.
        token: Sent only when ``url`` is on the host of the repository's API.
        api_url: The address of that API.
        check: Raises if the answer is not the file.

    Raises:
        RepositoryError: ``name`` is not a file name.
    """
    if name != Path(name).name or name in ("", ".."):
        raise RepositoryError(f"The repository lists a file whose name is not a file name: {name!r}.")
    where, api = urlsplit(url), urlsplit(api_url)
    headers = {"Authorization": f"Bearer {token}"} if (where.scheme, where.netloc) == (api.scheme, api.netloc) else {}
    partial = target_dir / f"{name}.part"
    try:
        with httpx.stream("GET", url, headers=headers, timeout=300) as response:
            if response.status_code != 200:
                response.read()
            check(response)
            with partial.open("wb") as handle:
                for chunk in response.iter_bytes():
                    handle.write(chunk)
        partial.replace(target_dir / name)
    finally:
        partial.unlink(missing_ok=True)
