"""What the schemas of the answers of the web API are made of: they are what the OpenAPI shows, and what the frontend's
types are generated from."""
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


# Where something running in the background stands, and the steps of a publication to one repository.
TaskState = Literal["running", "done", "error"]
TaskStage = Literal["preparing", "uploading", "releasing", "done"]


class Answer(BaseModel):
    """An answer whose schema says the keys it knows: one it does not say is passed on as it is. For what is read from
    files that may hold more, such as a report kept by another version."""

    model_config = ConfigDict(extra="allow")


class ExactAnswer(Answer):
    """An answer whose schema says exactly what the route answers: a key it does not say is refused, so the tests of the
    route fail when the two part."""

    model_config = ConfigDict(extra="forbid")


class FieldProblem(BaseModel):
    """A field of a request that does not match its schema: where it is and what is wrong. The value that was sent is never said:
    it may be a password."""

    type: str
    loc: list[str | int]
    msg: str


class Problem(BaseModel):
    """An error, as every route answers it (RFC 9457). It may hold members of its own."""

    model_config = ConfigDict(extra="allow")

    type: str
    title: str
    status: int
    detail: str | None = None
    instance: str | None = None
    # Only of a request that does not match its schema (422): each wrong field.
    errors: list[FieldProblem] | None = None


class OkAnswer(ExactAnswer):
    """A route that only says it was done."""
    ok: bool


class TaskAnswer(ExactAnswer):
    """Of a route that starts something in the background."""

    task_id: str


class FetchStatusAnswer(ExactAnswer):
    """Where a background fetch stands, with the folder it left or its error."""
    status: TaskState
    path: str | None
    error: str | None


class LocalSourceAnswer(ExactAnswer):
    """A working copy of a local product: "invalid" says why in `error`, and keeps its session."""

    status: Literal["valid", "invalid"]
    workingDir: str | None
    sourceDir: str
    # Only a YOLO dataset says it: the folder with the images, which for a zip is where it was extracted.
    datasetDir: str | None = None
    taskId: str
    error: str | None


class TaskStatusAnswer(Answer):
    """Where a background publication stands. What each repository adds as it goes is passed on."""

    status: TaskState
    stage: TaskStage | None = None
    error: str | None = None
    repo_url: str | None = None
    output_dir: str | None = None
    # Zenodo and B2SHARE: the record they made.
    record_url: str | None = None
    doi: str | None = None
    pid: str | None = None


class PublishedItemAnswer(Answer):
    """Something already published in a repository, to choose the one a new version is of. `id` is as the repository
    gives it."""

    id: Any = None
    title: Any = None
    version: Any = None
    published: Any = None
