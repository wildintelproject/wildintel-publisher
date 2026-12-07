"""What the schemas of the answers of the web API are made of: they are what the OpenAPI shows, and what the frontend's
types are generated from."""
from typing import Any

from pydantic import BaseModel, ConfigDict


class Answer(BaseModel):
    """An answer whose schema says the keys it knows: one it does not say is passed on as it is. For what is read from
    files that may hold more, such as a report kept by another version."""

    model_config = ConfigDict(extra="allow")


class ExactAnswer(BaseModel):
    """An answer whose schema says exactly what the route answers: a key it does not say is refused, so the tests of the
    route fail when the two part."""

    model_config = ConfigDict(extra="forbid")


class OkAnswer(ExactAnswer):
    """A route that only says it was done."""
    ok: bool


class TaskAnswer(ExactAnswer):
    """Of a route that starts something in the background."""

    task_id: str


class FetchStatusAnswer(ExactAnswer):
    """Where a background fetch stands, with the folder it left or its error."""
    status: str
    path: str | None
    error: str | None


class LocalSourceAnswer(ExactAnswer):
    """A working copy of a local product: "invalid" says why in `error`, and keeps its session."""

    status: str
    workingDir: str | None
    sourceDir: str
    # Only a YOLO dataset says it: the folder with the images, which for a zip is where it was extracted.
    datasetDir: str | None = None
    taskId: str
    error: str | None


class TaskStatusAnswer(Answer):
    """Where a background publication stands. What each repository adds as it goes is passed on."""

    status: str
    stage: str | None = None
    error: str | None = None
    repo_url: str | None = None
    output_dir: str | None = None


class PublishedItemAnswer(Answer):
    """Something already published in a repository, to choose the one a new version is of. `id` is as the repository
    gives it."""

    id: Any = None
    title: Any = None
    version: Any = None
    published: Any = None
