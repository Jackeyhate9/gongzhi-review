from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from .provider import ProviderMetadata


DisciplineLabel = Literal["architecture", "structure", "electrical", "unknown"]


class DisciplineClassification(BaseModel):
    discipline: DisciplineLabel
    confidence: float = Field(ge=0, le=1)
    reason: str
    metadata: ProviderMetadata
