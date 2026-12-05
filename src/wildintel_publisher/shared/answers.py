"""What the schemas of the answers of the web API are made of: they are what the OpenAPI shows, and what the frontend's
types are generated from."""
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
    ok: bool


class TaskAnswer(ExactAnswer):
    """Of a route that starts something in the background."""

    task_id: str


class FetchStatusAnswer(ExactAnswer):
    status: str
    path: str | None
    error: str | None


class LocalSourceAnswer(ExactAnswer):
    """A working copy of a local product: "invalid" says why in `error`, and keeps its session."""

    status: str
    workingDir: str | None
    sourceDir: str
    taskId: str
    error: str | None
