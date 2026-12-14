"""The errors of the web API as problem details (RFC 9457), as in wildintel-uploader: every error is answered as
``application/problem+json``,

    {"type": "https://…/errors/#not-prepared", "title": "A step is missing", "status": 400,
     "detail": "zenodo_record.json not found — run 'zenodo upload' before 'zenodo release'.",
     "instance": "/api/zenodo/release"}

``detail`` is what the app shows the person, ``type`` the kind of error, the same for every error of its kind, which a
page can tell one from another by; it names its entry in the documentation (``docs/errors.md``).

The routers say the status: what a module refuses is raised as an ``HTTPException`` *from* the error of the module, and
the handler takes the kind from that error (``KINDS``, by its class). An error with no kind of its own is
``about:blank``, titled as its status. A request that does not match its schema, and what fails unforeseen, are problems
too.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from http import HTTPStatus
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse

from wildintel_publisher.modules.backup.domain.archive import BackupError
from wildintel_publisher.modules.reports.domain.ports import BadFormat, ReportError
from wildintel_publisher.modules.sessions.domain.ports import InvalidSessionId
from wildintel_publisher.shared import errors
from wildintel_publisher.shared.answers import Problem
from wildintel_publisher.shared.native_dialog import NativeDialogUnavailable

logger = logging.getLogger(__name__)

MEDIA_TYPE = "application/problem+json"
# Where each kind is told: its entry in the documentation (docs/errors.md).
DOCS = "https://wildintelproject.github.io/wildintel-publisher/latest/errors/#"


@dataclass(frozen=True)
class Kind:
    """A kind of error: what ``type`` and ``title`` an error of it says.

    Attributes:
        slug: Its name, in the address of its entry in the documentation.
        title: What it is, the same for every error of the kind.
    """

    slug: str
    title: str

    @property
    def type(self) -> str:
        """The ``type`` of a problem of this kind: the address of its entry in the documentation."""
        return DOCS + self.slug


# By class: an error takes the kind of the nearest of its classes here.
KINDS: dict[type[BaseException], Kind] = {
    errors.InvalidProduct: Kind("invalid-product", "The product does not validate"),
    errors.LimitExceeded: Kind("limit-exceeded", "The product is over a limit of the repository"),
    errors.NotAccepted: Kind("not-accepted", "The repository does not take this product"),
    errors.NotPrepared: Kind("not-prepared", "A step is missing"),
    errors.AlreadyPublished: Kind("already-published", "It is already published"),
    errors.AlreadyRunning: Kind("already-running", "It is already running"),
    errors.InvalidRequest: Kind("invalid-value", "A value is not valid"),
    errors.InvalidValue: Kind("invalid-value", "A value is not valid"),
    errors.NotConfigured: Kind("not-configured", "The settings lack something"),
    errors.MissingCredentials: Kind("missing-credentials", "The credentials are missing"),
    errors.BadCredentials: Kind("bad-credentials", "The credentials were refused"),
    errors.RepositoryError: Kind("repository-failed", "The repository failed"),
    errors.NotEnoughSpace: Kind("not-enough-space", "The disk is too full"),
    errors.SourceError: Kind("source-failed", "The source could not give the product"),
    ReportError: Kind("report-refused", "The report can't be had"),
    BackupError: Kind("backup-refused", "The backup can't be restored"),
    BadFormat: Kind("invalid-value", "A value is not valid"),
    InvalidSessionId: Kind("unknown-session", "No such session"),
    NativeDialogUnavailable: Kind("no-folder-picker", "There is no folder picker"),
}

# The kinds the entry points say themselves.
INVALID_REQUEST = Kind("invalid-request", "The request is not valid")
SERVER_ERROR = Kind("server-error", "The app failed")
WRONG_HOST = Kind("wrong-host", "Not an address of the app")
WRONG_ORIGIN = Kind("wrong-origin", "Not a page of the app")
NOT_OPENED_BY_THE_APP = Kind("not-opened-by-the-app", "Not opened by the app")
OWN_KINDS = (INVALID_REQUEST, SERVER_ERROR, WRONG_HOST, WRONG_ORIGIN, NOT_OPENED_BY_THE_APP)


# What every route of the app says it may answer besides its own: to be given to ``FastAPI(responses=…)``, so that
# FastAPI's own 422, which this app does not answer, is not said either.
RESPONSES: dict[int | str, dict[str, Any]] = {"default": {"model": Problem, "description": "An error"}}


def describe(app: FastAPI) -> None:
    """Says in the OpenAPI that the errors are sent as ``application/problem+json``.

    Args:
        app: The app, made with ``responses=RESPONSES``.
    """
    generate = app.openapi

    def openapi() -> dict[str, Any]:
        """The OpenAPI of the app, with the media type of its errors.

        Returns:
            It.
        """
        schema = generate()  # kept by FastAPI: the same each time, so moving it twice does nothing
        for path in schema["paths"].values():
            for operation in path.values():
                content = operation["responses"].get("default", {}).get("content", {})
                if "application/json" in content:
                    content[MEDIA_TYPE] = content.pop("application/json")
        return schema

    app.openapi = openapi  # type: ignore[method-assign]


def kind_of(exc: BaseException | None) -> Kind | None:
    """The kind of an error.

    Args:
        exc: The error, or None.

    Returns:
        The kind of the nearest of its classes in ``KINDS``, or None when it has none.
    """
    if exc is None:
        return None
    return next((KINDS[cls] for cls in type(exc).__mro__ if cls in KINDS), None)


def problem(status: int, *, kind: Kind | None = None, detail: str | None = None, instance: str | None = None,
            **extra: Any) -> dict[str, Any]:
    """A problem detail.

    Args:
        status: The HTTP status.
        kind: Its kind; None for ``about:blank``, titled as its status.
        detail: What happened, for the person.
        instance: The address that was asked.
        **extra: Members of its own, such as ``errors``.

    Returns:
        The problem, without the members it has nothing for.
    """
    content = {
        "type": kind.type if kind else "about:blank", "title": kind.title if kind else HTTPStatus(status).phrase,
        "status": status, "detail": detail, "instance": instance, **extra,
    }
    return {key: value for key, value in content.items() if value is not None}


def answer(content: dict[str, Any], headers: dict[str, str] | None = None) -> JSONResponse:
    """The response that carries a problem.

    Args:
        content: The problem, as ``problem`` makes it.
        headers: Other headers of the response.

    Returns:
        The response, with the status of the problem.
    """
    return JSONResponse(content, status_code=content["status"], media_type=MEDIA_TYPE, headers=headers)


async def _http_exception(request: Request, exc: Exception) -> JSONResponse:
    """An ``HTTPException`` as a problem: its status, its words and the kind of the error it was raised from.

    Args:
        request: The request.
        exc: The exception.

    Returns:
        The response.
    """
    assert isinstance(exc, StarletteHTTPException)
    detail = exc.detail if isinstance(exc.detail, str) or exc.detail is None else str(exc.detail)
    content = problem(exc.status_code, kind=kind_of(exc.__cause__), detail=detail, instance=request.url.path)
    return answer(content, headers=getattr(exc, "headers", None))


def _where(loc: tuple | list) -> str:
    """Where in a request an error is, as a person reads it.

    Args:
        loc: Where, as Pydantic says it.

    Returns:
        The path, joined by dots.

    Examples:
        >>> _where(("body", "repos", 0))
        'repos.0'
    """
    parts = [str(part) for part in loc]
    if len(parts) > 1 and parts[0] in ("body", "query", "path", "header", "cookie"):
        parts = parts[1:]
    return ".".join(parts)


async def _invalid_request(request: Request, exc: Exception) -> JSONResponse:
    """A request that does not match the schema of its route: a 422 with each wrong field in ``errors``.

    Args:
        request: The request.
        exc: The validation error.

    Returns:
        The response.
    """
    assert isinstance(exc, RequestValidationError)
    found = jsonable_encoder(exc.errors())
    detail = "; ".join(f"{_where(e.get('loc', ()))}: {e.get('msg', '')}" for e in found) or None
    return answer(problem(422, kind=INVALID_REQUEST, detail=detail, instance=request.url.path, errors=found))


async def _unforeseen(request: Request, exc: Exception) -> JSONResponse:
    """What fails unforeseen: a 500, with its traceback in the log.

    Args:
        request: The request.
        exc: The error.

    Returns:
        The response.
    """
    logger.error("%s %s failed: %s", request.method, request.url.path, exc, exc_info=exc)
    return answer(problem(
        500, kind=SERVER_ERROR, detail="Something went wrong. The log of the app says what.", instance=request.url.path,
    ))


def install(app: FastAPI) -> None:
    """Answers every error of the app as a problem.

    Args:
        app: The app.
    """
    app.add_exception_handler(StarletteHTTPException, _http_exception)
    app.add_exception_handler(RequestValidationError, _invalid_request)
    app.add_exception_handler(Exception, _unforeseen)
