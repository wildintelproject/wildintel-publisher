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
from fastapi.utils import is_body_allowed_for_status_code
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import JSONResponse, Response

from wildintel_publisher.modules.backup.domain.archive import BackupError
from wildintel_publisher.modules.reports.domain.ports import BadFormat, ReportError
from wildintel_publisher.modules.sessions.domain.ports import InvalidSessionId
from wildintel_publisher.shared import errors
from wildintel_publisher.shared.answers import Problem
from wildintel_publisher.modules.files.domain.ports import NativeDialogUnavailable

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
NOT_SAME_ORIGIN = Kind("not-same-origin", "Not a request of this origin")
NOT_OPENED_BY_THE_APP = Kind("not-opened-by-the-app", "Not opened by the app")
OWN_KINDS = (INVALID_REQUEST, SERVER_ERROR, WRONG_HOST, WRONG_ORIGIN, NOT_SAME_ORIGIN, NOT_OPENED_BY_THE_APP)


# What the OpenAPI says of the errors of every route: to be given to ``FastAPI(responses=…)``.
RESPONSES: dict[int | str, dict[str, Any]] = {
    "4XX": {"model": Problem, "description": "A problem (RFC 9457): the request was refused."},
    422: {"model": Problem, "description": "A problem (RFC 9457): the request is not valid, or a record can't be."},
    "5XX": {"model": Problem, "description": "A problem (RFC 9457): the app failed."},
}


def _as_problem_media(schema: dict[str, Any]) -> dict[str, Any]:
    """Says in an OpenAPI that the errors of every route are ``application/problem+json``: FastAPI puts the schema of what
    ``RESPONSES`` says under the media type of the route (``application/json``).

    Args:
        schema: The OpenAPI of the app.

    Returns:
        The same, with the schema of ``Problem`` under ``application/problem+json``. Doing it again changes nothing.
    """
    for methods in schema.get("paths", {}).values():
        for operation in methods.values():
            if not isinstance(operation, dict):  # a path item may also hold ``parameters``, ``summary``…
                continue
            for response in operation.get("responses", {}).values():
                content = (response.get("content") if isinstance(response, dict) else None) or {}
                said = content.get("application/json", {}).get("schema", {})
                if str(said.get("$ref", "")).rsplit("/", 1)[-1] in ("Problem", "Problem-Output"):
                    moved = content.pop("application/json")
                    if not content.get(MEDIA_TYPE):  # what a route says of its own problems is kept
                        content[MEDIA_TYPE] = moved
    return schema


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


def _phrase(status: int) -> str:
    """The name of a status, as HTTP says it.

    Args:
        status: The HTTP status.

    Returns:
        Its name, or ``Error`` for one that HTTP has no name for.

    Examples:
        >>> _phrase(404), _phrase(499)
        ('Not Found', 'Error')
    """
    try:
        return HTTPStatus(status).phrase
    except ValueError:
        return "Error"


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
        "type": kind.type if kind else "about:blank", "title": kind.title if kind else _phrase(status),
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
    return JSONResponse(content, status_code=content.get("status") or 500, media_type=MEDIA_TYPE, headers=headers)


def _detail_and_extra(detail: Any) -> tuple[str | None, dict[str, Any]]:
    """What an ``HTTPException`` says, as the ``detail`` of a problem and its members of its own.

    Args:
        detail: Its ``detail``: words, or ``{"message", …}``.

    Returns:
        The words, and the rest.

    Examples:
        >>> _detail_and_extra({"field": "title", "message": "Too short."})
        ('Too short.', {'field': 'title'})
        >>> _detail_and_extra("No.")
        ('No.', {})
    """
    if isinstance(detail, dict):
        rest = {key: value for key, value in detail.items() if key != "message"}
        if "errors" in rest:  # the fields that are wrong, as a request that is not valid says them
            rest["errors"] = _fields(rest["errors"])
        return (str(detail["message"]) if "message" in detail else None), jsonable_encoder(rest)
    if detail is None or isinstance(detail, str):
        return detail, {}
    return str(detail), {}


async def _http_exception(request: Request, exc: Exception) -> Response:
    """An ``HTTPException`` as a problem: the kind of the error it was raised from, its status, its words.

    Args:
        request: The request.
        exc: The exception.

    Returns:
        The response.
    """
    assert isinstance(exc, StarletteHTTPException)
    if not is_body_allowed_for_status_code(exc.status_code):  # a 204 or a 304 has no body
        return Response(status_code=exc.status_code, headers=getattr(exc, "headers", None))
    words, extra = _detail_and_extra(exc.detail)
    kind = kind_of(exc.__cause__) or (SERVER_ERROR if exc.status_code >= 500 else None)
    content = problem(exc.status_code, kind=kind, detail=words, instance=request.url.path, **extra)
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


def _fields(errors: Any) -> list[dict[str, Any]]:
    """The fields that are wrong, as a problem says them: where and what, never the value that was sent (Pydantic's ``input``, which
    may be a password or a token, and which, if it were a ``NaN``, would make the answer itself fail).

    Args:
        errors: Those of Pydantic (``exc.errors()``).

    Returns:
        One ``{"type", "loc", "msg"}`` for each.

    Examples:
        >>> _fields([{"type": "missing", "loc": ("body", "name"), "msg": "Field required", "input": {"password": "x"}}])
        [{'type': 'missing', 'loc': ['body', 'name'], 'msg': 'Field required'}]
    """
    return [{"type": str(e.get("type", "")), "loc": jsonable_encoder(list(e.get("loc", ()))), "msg": str(e.get("msg", ""))}
            for e in errors]


async def _invalid_request(request: Request, exc: Exception) -> JSONResponse:
    """A request that does not match the schema of its route: a 422 with each wrong field in ``errors``.

    Args:
        request: The request.
        exc: The validation error.

    Returns:
        The response.
    """
    assert isinstance(exc, RequestValidationError)
    found = _fields(exc.errors())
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
    openapi = app.openapi

    def problem_openapi() -> dict[str, Any]:
        """The OpenAPI of the app, with the media type of its errors.

        Returns:
            It.
        """
        return _as_problem_media(openapi())

    app.openapi = problem_openapi  # type: ignore[method-assign]
