"""What the web API of the flows takes and answers."""
from __future__ import annotations

from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


class OpenFlowRequest(BaseModel):
    """Which record to repeat, and what the user decided after a flow stopped."""
    record_id: str
    path: Optional[str] = None
    version: Optional[str] = Field(default=None, max_length=64)
    resolved: dict[str, Literal["mine", "source"]] = {}
    flow_id: Optional[str] = None


class ConfirmFlowRequest(BaseModel):
    """Publishing what a flow prepared."""
    tokens: dict[Literal["hfh", "zenodo", "b2share"], str] = {}
    dry_run: bool = False


class StepAnswer(BaseModel):
    """One step."""
    status: Literal["pending", "running", "ok", "warning", "waiting", "failed"]
    message: str
    conflicts: list[dict[str, Any]] = []
    report_id: Optional[str] = None


class FlowTargetAnswer(BaseModel):
    """Where it will be published."""
    repo: str
    environment: Optional[str] = None


class FlowAnswer(BaseModel):
    """Where a flow stands. The configurations it will publish with are not told."""
    flow_id: str
    record_id: str
    title: str
    path: str
    version: Optional[str] = None
    previous_version: Optional[str] = None
    resolved: dict[str, str]
    running: bool
    ready: bool
    steps: dict[str, StepAnswer]
    targets: list[FlowTargetAnswer]
    needs_token: list[str]
    comparison: Optional[dict[str, Any]] = None
