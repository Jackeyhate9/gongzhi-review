from __future__ import annotations

from gongzhi_review.ai import AIService, get_ai_service, get_provider, get_provider_status
from gongzhi_review.ai.providers import BaseProvider, MockProvider, OllamaProvider, OpenAICompatibleProvider
from gongzhi_review.ai.schemas import (
    DisciplineClassification,
    IssueNarrative,
    ProviderMetadata,
    ProviderStatus,
    RegionVerification,
    ReportNarrative,
    TitleBlockExtraction,
)
from gongzhi_review.ai.schemas.drawing_classification import DisciplineLabel

__all__ = [
    "AIService",
    "BaseProvider",
    "DisciplineClassification",
    "DisciplineLabel",
    "IssueNarrative",
    "MockProvider",
    "OllamaProvider",
    "OpenAICompatibleProvider",
    "ProviderMetadata",
    "ProviderStatus",
    "RegionVerification",
    "ReportNarrative",
    "TitleBlockExtraction",
    "get_ai_service",
    "get_provider",
    "get_provider_status",
]
