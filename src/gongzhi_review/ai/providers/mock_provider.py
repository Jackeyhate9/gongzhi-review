from __future__ import annotations

from gongzhi_review.ai.schemas import (
    DisciplineClassification,
    IssueNarrative,
    ProviderMetadata,
    RegionVerification,
    ReportNarrative,
    TitleBlockExtraction,
)
from gongzhi_review.ai.schemas.drawing_classification import DisciplineLabel
from gongzhi_review.ai.call_log import ProviderCallLogger

from .base import BaseProvider


class MockProvider(BaseProvider):
    name = "mock"
    supports_vision = True

    def __init__(self, logger: ProviderCallLogger | None = None) -> None:
        self.logger = logger or ProviderCallLogger()

    def _metadata(self, raw_error: str | None = None, modality: str = "text") -> ProviderMetadata:
        return ProviderMetadata(provider=self.name, fallback_used=raw_error is not None, raw_error=raw_error, modality=modality)

    def classify_discipline(self, filename: str, extracted_text: str = "") -> DisciplineClassification:
        self._log("drawing_classification", "text")
        haystack = f"{filename} {extracted_text}".lower()
        if any(token in haystack for token in ["arch", "a-plan", "architecture", "建筑"]):
            discipline: DisciplineLabel = "architecture"
        elif any(token in haystack for token in ["struct", "s-plan", "structure", "结构"]):
            discipline = "structure"
        elif any(token in haystack for token in ["elec", "e-plan", "electrical", "电气"]):
            discipline = "electrical"
        else:
            discipline = "unknown"
        confidence = 0.9 if discipline != "unknown" else 0.4
        return DisciplineClassification(
            discipline=discipline,
            confidence=confidence,
            reason="基于文件名和已提取文字的确定性 Mock 分类。",
            metadata=self._metadata(),
        )

    def extract_title_block(self, filename: str, extracted_text: str = "") -> TitleBlockExtraction:
        self._log("title_block", "text")
        text = f"{filename}\n{extracted_text}"
        sheet_number = None
        for token in text.replace("_", "-").replace(".", " ").split():
            upper = token.upper()
            if "-PLAN-" in upper or upper.startswith(("A-", "S-", "E-")):
                sheet_number = upper.strip(" ,;")
                break
        return TitleBlockExtraction(
            title=filename.rsplit(".", 1)[0] or None,
            sheet_number=sheet_number,
            scale="1:100" if "1:100" in text else None,
            version="A" if "版本 A" in text or "version a" in text.lower() else None,
            confidence=0.72 if sheet_number else 0.45,
            reason="Mock 标题栏抽取仅使用文件名和文本启发式。",
            metadata=self._metadata(),
        )

    def verify_region(self, issue_title: str, evidence_file: str, bbox: list[float]) -> RegionVerification:
        self._log("region_verification", "vision")
        return RegionVerification(
            verdict="uncertain",
            confidence=0.5,
            observations=[f"已生成证据区域：{bbox}", "Mock 模式不读取真实图像内容。"],
            recommendation="请由专业人员结合图纸原件复核该定位区域。",
            metadata=self._metadata(modality="vision"),
        )

    def explain_issue(self, title: str, severity: str) -> IssueNarrative:
        self._log("issue_explanation", "text")
        return IssueNarrative(
            summary=f"{title}，风险等级为 {severity}，需要由专业人员复核。",
            recommendation="请结合原图、定位框和项目设计条件人工确认后再决定整改措施。",
            metadata=self._metadata(),
        )

    def report_summary(self, issue_count: int) -> ReportNarrative:
        self._log("report_summary", "text")
        return ReportNarrative(
            summary=f"本次审查发现 {issue_count} 项结构化规则问题。AI 检测结果仅作为设计校核与人工审图辅助，最终结论应由具备相应资格的专业人员确认。",
            metadata=self._metadata(),
        )

    def _log(self, capability: str, modality: str) -> None:
        self.logger.log({"provider": self.name, "capability": capability, "modality": modality, "ok": True, "mock": True})
