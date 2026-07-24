from __future__ import annotations

from pathlib import Path

from gongzhi_review.ai.capability_router import get_provider_status as routed_provider_status
from gongzhi_review.ai.capability_router import get_text_provider, get_vision_provider
from gongzhi_review.ai.providers import BaseProvider
from gongzhi_review.ai.schemas import (
    DisciplineClassification,
    IssueNarrative,
    ProviderStatus,
    RegionVerification,
    ReportNarrative,
    TitleBlockExtraction,
)


class AIService:
    def __init__(self, text_provider: BaseProvider | None = None, vision_provider: BaseProvider | None = None) -> None:
        self.text_provider = text_provider or get_text_provider()
        self.vision_provider = vision_provider or get_vision_provider()

    def classify_discipline(self, filename: str, extracted_text: str = "") -> DisciplineClassification:
        return self.text_provider.classify_discipline(filename, extracted_text)

    def extract_title_block(self, filename: str, extracted_text: str = "") -> TitleBlockExtraction:
        return self.text_provider.extract_title_block(filename, extracted_text)

    def verify_region(self, issue_title: str, evidence_file: str, bbox: list[float]) -> RegionVerification:
        return self.vision_provider.verify_region(issue_title, evidence_file, bbox)

    def explain_issue(self, title: str, severity: str) -> IssueNarrative:
        return self.text_provider.explain_issue(title, severity)

    def report_summary(self, issue_count: int) -> ReportNarrative:
        return self.text_provider.report_summary(issue_count)

    def connection_test(self) -> dict[str, object]:
        text_result = self.text_provider.report_summary(0)
        sample_image = Path("data/real_format_sample/architecture_real_sample.png")
        evidence_file = str(sample_image) if sample_image.exists() else ""
        vision_result = self.vision_provider.verify_region("连接测试", evidence_file, [0, 0, 1, 1])
        return {
            "ok": True,
            "text_provider": text_result.metadata.provider,
            "text_fallback_used": text_result.metadata.fallback_used,
            "vision_provider": vision_result.metadata.provider,
            "vision_fallback_used": vision_result.metadata.fallback_used,
            "vision_verdict": vision_result.verdict,
            "vision_image_sent": bool(evidence_file),
        }


def get_ai_service() -> AIService:
    return AIService()


def get_provider() -> BaseProvider:
    return get_ai_service().text_provider


def get_provider_status() -> ProviderStatus:
    return routed_provider_status()
