from __future__ import annotations

from abc import ABC, abstractmethod

from gongzhi_review.ai.schemas import (
    DisciplineClassification,
    IssueNarrative,
    RegionVerification,
    ReportNarrative,
    TitleBlockExtraction,
)


class BaseProvider(ABC):
    name = "base"
    supports_text = True
    supports_vision = False

    @abstractmethod
    def classify_discipline(self, filename: str, extracted_text: str = "") -> DisciplineClassification:
        raise NotImplementedError

    @abstractmethod
    def extract_title_block(self, filename: str, extracted_text: str = "") -> TitleBlockExtraction:
        raise NotImplementedError

    @abstractmethod
    def verify_region(self, issue_title: str, evidence_file: str, bbox: list[float]) -> RegionVerification:
        raise NotImplementedError

    @abstractmethod
    def explain_issue(self, title: str, severity: str) -> IssueNarrative:
        raise NotImplementedError

    @abstractmethod
    def report_summary(self, issue_count: int) -> ReportNarrative:
        raise NotImplementedError
