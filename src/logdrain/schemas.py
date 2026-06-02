from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict


class IngestRequest(BaseModel):
    lines: list[str]


class IngestResult(BaseModel):
    cluster_id: int
    template: str
    is_new: bool


class IngestResponse(BaseModel):
    results: list[IngestResult]


class TemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cluster_id: int
    template: str
    token_count: int
    count: int
    example_line: str
    first_seen: datetime
    last_seen: datetime


class AnomalyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cluster_id: int
    kind: str
    z_score: float
    observed: float
    baseline: float
    detected_at: datetime
