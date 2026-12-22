"""MediaProbe over HTTP."""
from __future__ import annotations

import httpx

from wildintel_publisher.modules.products.domain.ports import MediaProbe


class HttpMediaProbe(MediaProbe):
    """``MediaProbe`` that asks for the headers of an address, and for its first byte if the server does not answer to that."""

    def __init__(self, timeout: float = 15.0) -> None:
        """Sets how long to wait.

        Args:
            timeout: Seconds for each request.
        """
        self._timeout = timeout

    def head(self, address: str) -> tuple[int | None, str | None]:
        """See ``MediaProbe.head``."""
        try:
            with httpx.Client(follow_redirects=True, timeout=self._timeout) as client:
                response = client.head(address)
                if response.status_code in (403, 405, 501):
                    # Some servers answer nothing useful to HEAD: the first byte tells the same.
                    with client.stream("GET", address, headers={"Range": "bytes=0-0"}) as streamed:
                        return streamed.status_code if streamed.status_code != 206 else 200, streamed.headers.get("content-type")
                return response.status_code, response.headers.get("content-type")
        except httpx.HTTPError:
            return None, None
