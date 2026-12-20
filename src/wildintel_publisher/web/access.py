"""Who may use the local API, as in wildintel-uploader. The app listens on 127.0.0.1 only, but that is not enough:

- **DNS rebinding.** A page of another site whose name is made to resolve to 127.0.0.1 is of the same origin for the browser, and could read
  every answer, the settings file with its tokens and passwords among them. Its requests say the name of that site in their ``Host`` header:
  only those that say a name of this computer (``allowed_hosts``) are answered; the rest get a 400.
- **Other pages open in the browser.** A page of another site can send a request without reading the answer, and CORS does not stop it. A
  request that may change something and says an ``Origin`` is answered only when it is the app's own; the rest get a 403. The cookie below is
  not enough for this: ``SameSite`` takes no notice of the port, so a page served on another port of this computer would send it.
- **Other processes and users of the computer.** When the app is started (``web.app_entry``) it makes a token, and opens the browser at
  ``/?token=…``: that first load is answered with a cookie (``HttpOnly``, ``SameSite=Strict``) and sent on to the address without the token,
  so it stays neither in the history nor in the address bar. From then on the API, and its description (``/openapi.json``, ``/docs``,
  ``/redoc``), answer only who has the cookie, and the rest get a 401; what changes something must besides be said by the browser to be of
  this origin (``Sec-Fetch-Site``), and a WebSocket asks for the cookie too. A
  cookie, and not a header, because the downloads are reached through links the page does not fetch itself. ``/api/health`` stays open, so
  the page can tell that the server is down.

With no token (``wpcli`` in development, the tests) the cookie is not asked for, and the pages of ``trusted_origins`` (the development server
of the frontend) are taken as the app's own.
"""
from __future__ import annotations

import logging
import re
import secrets
from collections.abc import Callable, Iterable
from urllib.parse import quote

from starlette.datastructures import Headers, MutableHeaders
from starlette.requests import HTTPConnection, Request
from starlette.responses import RedirectResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send
from starlette.websockets import WebSocketClose

from wildintel_publisher.entrypoints.api import problems

# What is answered without the cookie: whether the server is up.
OPEN_PATHS = frozenset({"/api/health"})
# What asks for the cookie: the API and its description.
GUARDED_PATHS = frozenset({"/api", "/openapi.json", "/redoc", "/docs"})
GUARDED_PREFIXES = ("/api/", "/docs/", "/redoc/")
# The methods that change nothing: their Origin is not looked at, as a page of another site cannot read their answer.
SAFE_METHODS = frozenset({"GET", "HEAD", "OPTIONS"})
NOT_OPENED_BY_THE_APP = (
    "This page was not opened by the app. Close it and open the app again, or open the address the app printed when it started."
)

_token: str | None = None


def use_token(token: str | None) -> None:
    """Says the token the API asks for, from now on.

    Args:
        token: The token; None for none, and the cookie is not asked for.
    """
    global _token
    _token = token


def new_token() -> str:
    """A token, made at random.

    Returns:
        43 characters that can go in an address.
    """
    return secrets.token_urlsafe(32)


def current_token() -> str | None:
    """The token the API asks for.

    Returns:
        It, or None.
    """
    return _token


def host_of(header: str) -> str:
    """The name of a ``Host`` header, without its port.

    Args:
        header: The header: ``localhost:8767``, ``[::1]:8767``…

    Returns:
        The name, in lower case.

    Examples:
        >>> host_of("LocalHost:8767"), host_of("[::1]:8767"), host_of("127.0.0.1")
        ('localhost', '[::1]', '127.0.0.1')
    """
    header = header.strip().lower()
    if header.startswith("["):
        end = header.find("]")
        return header[:end + 1] if end != -1 else header
    return header.rsplit(":", 1)[0] if header.count(":") == 1 else header


def cookie_name(port: int | None) -> str:
    """The name of the cookie, with the port: two instances of the app on two ports keep a cookie each.

    Args:
        port: The port the app listens on.

    Returns:
        The name.

    Examples:
        >>> cookie_name(8767)
        'wildintel_publisher_access_8767'
    """
    return f"wildintel_publisher_access_{port or 0}"


def _same(given: str, token: str) -> bool:
    """Whether what was given is the token, taking the same time whatever it is.

    Args:
        given: What a request says.
        token: The token.

    Returns:
        True when they are equal.

    Examples:
        >>> _same("abc", "abc"), _same("año", "abc")
        (True, False)
    """
    return secrets.compare_digest(given.encode(), token.encode())


def _same_origin_only(send: Send) -> Send:
    """``send``, adding ``Cross-Origin-Resource-Policy: same-origin`` to the answer.

    Args:
        send: The ASGI send.

    Returns:
        The one to use in its place.
    """
    async def with_policy(message: Message) -> None:
        if message["type"] == "http.response.start":
            MutableHeaders(scope=message)["Cross-Origin-Resource-Policy"] = "same-origin"
        await send(message)
    return with_policy


class LocalAccess:
    """The ASGI middleware that answers only this computer's names, the app's own pages and, with a token, who has its cookie."""

    def __init__(
        self, app: ASGIApp, allowed_hosts: Iterable[str], trusted_origins: Iterable[str] = (),
        token: Callable[[], str | None] = current_token,
    ):
        """Wraps an app.

        Args:
            app: The app.
            allowed_hosts: The names a request may say in its ``Host``.
            trusted_origins: Other pages that may change things when there is no token.
            token: Gives the token, asked at each request; None for none.
        """
        self.app = app
        self.allowed_hosts = frozenset(host_of(h) for h in allowed_hosts)      # the same form as the host of a request
        self.trusted_origins = frozenset(o.lower().rstrip("/") for o in trusted_origins)
        self.token = token

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """Answers a request that may be answered, and refuses the rest.

        Args:
            scope: The ASGI scope.
            receive: The ASGI receive.
            send: The ASGI send.
        """
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        websocket = scope["type"] == "websocket"
        if not websocket:
            send = _same_origin_only(send)
        headers = Headers(scope=scope)
        host = headers.get("host", "")
        path = scope["path"]

        async def refuse(status: int, kind: problems.Kind, detail: str) -> None:
            """Answers with a problem instead of going on.

            Args:
                status: HTTP status.
                kind: The kind of problem.
                detail: What to tell.
            """
            await problems.answer(problems.problem(status, kind=kind, detail=detail, instance=path))(scope, receive, send)

        if host_of(host) not in self.allowed_hosts:
            if websocket:
                await WebSocketClose(1008)(scope, receive, send)
                return
            await refuse(400, problems.WRONG_HOST, "Invalid host header.")
            return
        token = self.token()
        if websocket:       # no route of the app is one, but whatever is added asks for the cookie too
            name = cookie_name((scope.get("server") or (None, None))[1])
            if token is not None and not _same(HTTPConnection(scope).cookies.get(name, ""), token):
                await WebSocketClose(1008)(scope, receive, send)
                return
            await self.app(scope, receive, send)
            return
        origin = headers.get("origin")
        if origin is not None and scope["method"] not in SAFE_METHODS:
            own = {f"{scope['scheme']}://{host}".lower()}
            if token is None:
                own |= self.trusted_origins
            if origin.lower() not in own:
                await refuse(403, problems.WRONG_ORIGIN, "This request comes from a page that is not the app's.")
                return
        if token is None:
            await self.app(scope, receive, send)
            return
        request = Request(scope)
        name = cookie_name((scope.get("server") or (None, None))[1])
        given = request.query_params.get("token")
        if given is not None and request.method == "GET" and _same(given, token):
            # The first load: the cookie, and the same address without the token.
            query = request.url.remove_query_params("token").query
            # One slash at the start, not two: "//host" is an address of another site to the browser.
            target = scope["raw_path"].decode("ascii", "replace") if scope.get("raw_path") else quote(path)
            answer = RedirectResponse("/" + target.lstrip("/") + (f"?{query}" if query else ""), status_code=303)
            answer.set_cookie(name, token, httponly=True, samesite="strict", path="/")
            await answer(scope, receive, send)
            return
        # as the router sees it: without the prefix an ASGI server may put before it, and without a final slash
        root = scope.get("root_path") or ""
        inside = (path[len(root):] if root and path.startswith(root) else path).rstrip("/") or "/"
        guarded = (inside in GUARDED_PATHS or inside.startswith(GUARDED_PREFIXES)) and inside not in OPEN_PATHS
        if guarded and scope["method"] not in SAFE_METHODS and headers.get("sec-fetch-site", "same-origin") not in ("same-origin", "none"):
            # a page of another port of 127.0.0.1 is of the same site, so it carries the cookie
            await refuse(403, problems.NOT_SAME_ORIGIN, "A request of another origin is not answered.")
            return
        if guarded and not _same(request.cookies.get(name, ""), token):
            await refuse(401, problems.NOT_OPENED_BY_THE_APP, NOT_OPENED_BY_THE_APP)
            return
        await self.app(scope, receive, send)


class HideToken(logging.Filter):
    """Hides the token in what the log writes: the address of the first load, in uvicorn's access log."""

    _TOKEN = re.compile(r"(token=)[^\s&\"']+")

    def filter(self, record: logging.LogRecord) -> bool:
        """Hides the token of a record.

        Args:
            record: What is written.

        Returns:
            True: the record is written, the token hidden.
        """
        def hide(value: object) -> object:
            """``value`` without the token it may hold.

            Args:
                value: An argument of the record.

            Returns:
                It, the token hidden.
            """
            return self._TOKEN.sub(r"\1…", value) if isinstance(value, str) else value

        if isinstance(record.args, tuple):
            record.args = tuple(hide(a) for a in record.args)
        elif isinstance(record.args, dict):
            record.args = {key: hide(value) for key, value in record.args.items()}
        record.msg = self._TOKEN.sub(r"\1…", str(record.msg))
        return True
