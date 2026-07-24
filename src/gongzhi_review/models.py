from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


Discipline = Literal["architecture", "structure", "electrical", "unknown"]
ObjectType = Literal["grid", "wall", "column", "door", "opening", "equipment", "dimension", "text", "room"]
Severity = Literal["critical", "high", "medium", "low", "info"]
Category = Literal["completeness", "compliance", "coordination", "quality"]
ReviewStatus = Literal["pending", "confirmed", "rejected", "false_positive"]


class Geometry(BaseModel):
    type: Literal["point", "line", "polygon", "bbox"]
    coordinates: list[Any]


class SourceRef(BaseModel):
    file: str
    page: int = 1
    layer: str | None = None
    parser: str
    confidence: float = Field(ge=0, le=1)


class EngineeringObject(BaseModel):
    object_id: str
    project_id: str
    drawing_id: str
    discipline: Discipline
    object_type: ObjectType
    label: str | None = None
    geometry: Geometry
    bbox: list[float] = Field(min_length=4, max_length=4)
    level: str | None = None
    elevation: float = 0
    dimensions: dict[str, Any] = Field(default_factory=dict)
    properties: dict[str, Any] = Field(default_factory=dict)
    source: SourceRef


class Drawing(BaseModel):
    drawing_id: str
    project_id: str
    discipline: Discipline
    title: str | None = None
    sheet_number: str | None = None
    file_type: str
    file_path: str
    scale: str | None = None
    version: str | None = None
    level: str | None = None
    ai_classification: dict[str, Any] | None = None
    title_block: dict[str, Any] | None = None


class Evidence(BaseModel):
    evidence_id: str
    drawing_id: str
    object_ids: list[str] = Field(default_factory=list)
    bbox: list[float] = Field(min_length=4, max_length=4)
    note: str
    file: str
    region_file: str | None = None
    ai_verification: dict[str, Any] = Field(default_factory=dict)


class IssueLocation(BaseModel):
    grid: str | None = None
    level: str | None = None
    bbox: list[float] = Field(default_factory=list)


class Issue(BaseModel):
    issue_id: str
    rule_id: str
    category: Category
    disciplines: list[Discipline]
    severity: Severity
    title: str
    description: str
    drawing_refs: list[str] = Field(default_factory=list)
    object_refs: list[str] = Field(default_factory=list)
    location: IssueLocation
    detected_values: dict[str, Any] = Field(default_factory=dict)
    required_values: dict[str, Any] = Field(default_factory=dict)
    evidence: list[Evidence] = Field(default_factory=list)
    ai_explanation: dict[str, Any] | None = None
    confidence: float = Field(ge=0, le=1)
    review_status: ReviewStatus = "pending"
    review_note: str | None = None
    generated_by: Literal["rule_engine", "geometry_engine", "llm_assistant"]
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class RuleDefinition(BaseModel):
    rule_id: str
    name: str
    version: str
    enabled: bool = True
    category: Category
    disciplines: list[Discipline]
    required_inputs: list[str] = Field(default_factory=list)
    check_type: str
    parameters: dict[str, Any] = Field(default_factory=dict)
    severity: Severity
    evidence_requirements: list[str] = Field(default_factory=list)
    failure_policy: dict[str, str] = Field(default_factory=dict)
    source_type: str
    source_reference: str
    disclaimer: str
    tests: list[dict[str, Any]] = Field(default_factory=list)


class ProjectState(BaseModel):
    project_id: str
    name: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    drawings: list[Drawing] = Field(default_factory=list)
    objects: list[EngineeringObject] = Field(default_factory=list)
    issues: list[Issue] = Field(default_factory=list)
    report_path: str | None = None


class ProviderMode(str, Enum):
    mock = "mock"
    openai = "openai"
    ollama = "ollama"
