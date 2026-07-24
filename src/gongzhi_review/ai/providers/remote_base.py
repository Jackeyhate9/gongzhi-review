from __future__ import annotations

from typing import Any, TypeVar

from pydantic import BaseModel

from gongzhi_review.ai.call_log import ProviderCallLogger
from gongzhi_review.ai.json_repair import loads_json_object
from gongzhi_review.ai.prompts import load_prompt
from gongzhi_review.ai.retry import retry
from gongzhi_review.ai.schemas import (
    DisciplineClassification,
    IssueNarrative,
    ProviderMetadata,
    RegionVerification,
    ReportNarrative,
    TitleBlockExtraction,
)

from .base import BaseProvider
from .mock_provider import MockProvider


SchemaT = TypeVar("SchemaT", bound=BaseModel)


class RemoteProvider(BaseProvider):
    system_prompt = (
        "You are a constrained assistant for an industrial drawing review MVP. "
        "Return only compact JSON matching the requested schema. Do not cite or invent formal code clauses."
    )

    def __init__(
        self,
        fallback: MockProvider | None = None,
        timeout: float = 20.0,
        max_retries: int = 1,
        logger: ProviderCallLogger | None = None,
    ) -> None:
        self.fallback = fallback or MockProvider()
        self.timeout = timeout
        self.max_retries = max(1, max_retries)
        self.logger = logger or ProviderCallLogger()

    def classify_discipline(self, filename: str, extracted_text: str = "") -> DisciplineClassification:
        schema = {"discipline": "architecture|structure|electrical|unknown", "confidence": "number 0..1", "reason": "short reason"}
        prompt = f"{load_prompt('drawing_classification_v1.txt')}\nfilename={filename}\ntext={extracted_text[:1200]}\nschema={schema}"
        return self._safe_call("drawing_classification", prompt, DisciplineClassification, self.fallback.classify_discipline(filename, extracted_text))

    def extract_title_block(self, filename: str, extracted_text: str = "") -> TitleBlockExtraction:
        schema = {"title": "string|null", "sheet_number": "string|null", "scale": "string|null", "version": "string|null", "confidence": "number 0..1", "reason": "short reason"}
        prompt = f"{load_prompt('title_block_extraction_v1.txt')}\nfilename={filename}\ntext={extracted_text[:2000]}\nschema={schema}"
        return self._safe_call("title_block", prompt, TitleBlockExtraction, self.fallback.extract_title_block(filename, extracted_text))

    def verify_region(self, issue_title: str, evidence_file: str, bbox: list[float]) -> RegionVerification:
        schema = {"verdict": "supports_issue|contradicts_issue|uncertain", "confidence": "number 0..1", "observations": ["short"], "recommendation": "manual review recommendation"}
        prompt = f"{load_prompt('region_verification_v1.txt')}\nissue={issue_title}\nevidence_file={evidence_file}\nbbox={bbox}\nschema={schema}"
        return self._safe_call(
            "region_verification",
            prompt,
            RegionVerification,
            self.fallback.verify_region(issue_title, evidence_file, bbox),
            modality="vision",
            image_path=evidence_file,
        )

    def explain_issue(self, title: str, severity: str) -> IssueNarrative:
        schema = {"summary": "short issue explanation", "recommendation": "manual-review-safe recommendation"}
        prompt = f"{load_prompt('issue_explanation_v1.txt')}\ntitle={title}\nseverity={severity}\nschema={schema}"
        return self._safe_call("issue_explanation", prompt, IssueNarrative, self.fallback.explain_issue(title, severity))

    def report_summary(self, issue_count: int) -> ReportNarrative:
        schema = {"summary": "short report summary"}
        prompt = f"{load_prompt('report_summary_v1.txt')}\nissue_count={issue_count}\nschema={schema}"
        return self._safe_call("report_summary", prompt, ReportNarrative, self.fallback.report_summary(issue_count))

    def _safe_call(
        self,
        capability: str,
        prompt: str,
        schema: type[SchemaT],
        fallback_value: SchemaT,
        modality: str = "text",
        image_path: str | None = None,
    ) -> SchemaT:
        event = {"provider": self.name, "capability": capability, "modality": modality, "ok": False}
        try:
            payload = retry(lambda: self._complete_json(prompt, modality=modality, image_path=image_path), attempts=self.max_retries)
            if not isinstance(payload, dict):
                raise ValueError("Provider response was not a JSON object")
            payload = self._normalize_payload(payload)
            payload["metadata"] = ProviderMetadata(provider=self.name, model=self._model_for_modality(modality), modality=modality)
            result = schema.model_validate(payload)
            event["ok"] = True
            return result
        except Exception as exc:
            data = fallback_value.model_dump()
            data["metadata"] = ProviderMetadata(provider=self.name, fallback_used=True, raw_error=str(exc), model=self._model_for_modality(modality), modality=modality).model_dump()
            return schema.model_validate(data)
        finally:
            event["prompt_chars"] = len(prompt)
            event["model"] = self._model_for_modality(modality)
            event["image_path_present"] = bool(image_path)
            self.logger.log(event)

    def _loads_json_object(self, content: str) -> dict[str, Any]:
        return loads_json_object(content)

    def _normalize_payload(self, payload: dict[str, Any]) -> dict[str, Any]:
        normalized = dict(payload)
        if isinstance(normalized.get("observations"), list):
            normalized["observations"] = [str(item) for item in normalized["observations"]]
        return normalized

    def _complete_json(self, prompt: str, modality: str = "text", image_path: str | None = None) -> dict[str, Any]:
        raise NotImplementedError

    def _model_for_modality(self, modality: str) -> str | None:
        if modality == "vision":
            return getattr(self, "vision_model", None) or getattr(self, "model", None)
        return getattr(self, "model", None)
