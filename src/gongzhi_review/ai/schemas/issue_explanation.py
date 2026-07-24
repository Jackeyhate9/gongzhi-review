from __future__ import annotations

from pydantic import BaseModel

from .provider import ProviderMetadata


class IssueNarrative(BaseModel):
    summary: str
    recommendation: str
    metadata: ProviderMetadata
