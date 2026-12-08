"""What the web API of the record of publications takes and answers."""
from typing import Any, Literal

from pydantic import BaseModel, Field

from wildintel_publisher.shared.answers import Answer, ExactAnswer


class AddPublishedRequest(BaseModel):
    """Something published before there were records, by one identifier of it."""
    product_type: Literal["camtrapdp", "yolo", "software", "ai_model", "image_gallery"]
    repo: Literal["hfh", "zenodo", "b2share", "gbif"]
    identifier: str = Field(min_length=1)


class ApplyChangesRequest(BaseModel):
    """The fields of the source now, to put the user's changes over."""
    section: Literal["datapackage", "data_yaml"]
    fields: dict[str, Any]


class CompareRequest(BaseModel):
    """The product to compare with the last version."""
    input_dir: str


class TargetAnswer(Answer):
    """One repository of one version."""
    repo: str
    id: str | None = None
    environment: str | None = None
    url: str | None = None
    doi: str | None = None
    pid: str | None = None


class VersionAnswer(Answer):
    """One publication."""
    version: str | None = None
    published_at: str | None = None
    counts: dict[str, int]
    targets: list[TargetAnswer]


class SourceAnswer(Answer):
    """Where a product comes from, with no credential."""
    kind: str
    params: dict[str, Any]


class RecordAnswer(Answer):
    """The record of a published product."""
    id: str
    product_type: str
    title: str
    sandbox: bool
    source: SourceAnswer | None = None
    changes: dict[str, dict[str, dict[str, Any]]]
    options: dict[str, Any]
    recipe: dict[str, Any] | None = None
    versions: list[VersionAnswer]
    created_at: str
    updated_at: str


class ConflictAnswer(ExactAnswer):
    """A field the user had edited and the source has changed since."""
    field: str
    yours: Any
    theirs: Any
    was: Any


class AppliedChangesAnswer(ExactAnswer):
    """The values to apply over the source, and where they part from it."""
    values: dict[str, Any]
    conflicts: list[ConflictAnswer]


class ComparisonAnswer(ExactAnswer):
    """How much the product holds, now and in the last version."""
    previous_version: str | None
    previous: dict[str, int]
    current: dict[str, int]
