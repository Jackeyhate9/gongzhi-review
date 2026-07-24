from __future__ import annotations

import json
import os
import sys
import shutil
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from gongzhi_review.adapters import build_uploaded_project
from gongzhi_review.evidence import attach_evidence_artifacts
from gongzhi_review.ocr import OCRService
from gongzhi_review.report import render_report
from gongzhi_review.rules import load_rules, run_rules


def main() -> int:
    data_dir = Path("data/external_test")
    artifact_dir = Path("artifacts/external_test")
    artifact_dir.mkdir(parents=True, exist_ok=True)
    pdfs = sorted(data_dir.glob("*.pdf")) + sorted(data_dir.glob("*.PDF"))
    if not pdfs:
        print("No external PDF found. Run scripts/download_external_test_drawing.py first.")
        return 2
    pdf = pdfs[0]
    state = build_uploaded_project("external-blind-test", "公开外部图纸盲测", [pdf], discipline="unknown")
    rules = load_rules(Path("rules"))
    state.issues = run_rules(state, rules)
    state.issues = _limit_external_issues(state.issues)
    ai_issue_limit = _int_env("EXTERNAL_TEST_AI_ISSUE_LIMIT", 1)
    attach_evidence_artifacts(state, artifact_dir, ai_issue_limit=ai_issue_limit)
    render_report(state, rules, artifact_dir / "report.html")
    _copy_if_exists(data_dir / "download.json", artifact_dir / "download.json")
    _copy_if_exists(data_dir / "sources.json", artifact_dir / "source.json")
    text_objects = [obj for obj in state.objects if obj.source.parser == "pymupdf_text"]
    _write_json(artifact_dir / "native_text.json", {"blocks": [obj.model_dump(mode="json") for obj in text_objects]})
    for provider, filename in [
        ("windows-ocr", "windows_ocr.json"),
        ("paddle", "paddle_ocr.json"),
        ("unlimited-ocr", "unlimited_ocr.json"),
        ("vision", "vision_ocr.json"),
    ]:
        blocks, results = OCRService(provider).extract(pdf, [0, 0, 100, 100])
        _write_json(
            artifact_dir / filename,
            {"provider": provider, "blocks": [block.model_dump(mode="json") for block in blocks], "results": [r.model_dump(mode="json") for r in results]},
        )
    windows_blocks, _ = OCRService("windows-ocr").extract(pdf, [0, 0, 100, 100])
    merged_blocks = [
        {"source": "pdf_native", "text": obj.properties.get("text"), "bbox": obj.bbox}
        for obj in text_objects
        if isinstance(obj.properties, dict) and obj.properties.get("text")
    ] + [{"source": block.source, "text": block.text, "bbox": block.bbox} for block in windows_blocks]
    _write_json(artifact_dir / "merged_ocr.json", {"blocks": merged_blocks})
    _write_json(artifact_dir / "parsing.json", {"objects": [obj.model_dump(mode="json") for obj in state.objects]})
    _write_json(artifact_dir / "issues.json", {"issues": [issue.model_dump(mode="json") for issue in state.issues]})
    _write_json(artifact_dir / "title_block.json", {"drawings": [drawing.model_dump(mode="json") for drawing in state.drawings]})
    _write_json(artifact_dir / "discipline.json", {"discipline": state.drawings[0].discipline if state.drawings else "unknown"})
    _write_json(artifact_dir / "ai_logs.json", {"note": "See artifacts/provider_calls.jsonl for global provider call logs if present."})
    (artifact_dir / "comparison.md").write_text(_comparison(), encoding="utf-8")
    print(f"Wrote external test artifacts to {artifact_dir}")
    return 0


def _write_json(path: Path, payload: object) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _copy_if_exists(source: Path, target: Path) -> None:
    if source.exists():
        shutil.copyfile(source, target)
    elif not target.exists():
        _write_json(target, {"missing": str(source)})


def _int_env(name: str, default: int) -> int:
    try:
        return max(0, int(os.getenv(name, str(default))))
    except ValueError:
        return default


def _limit_external_issues(issues: list) -> list:
    limit = _int_env("EXTERNAL_TEST_MAX_ISSUES", 25)
    if not limit or len(issues) <= limit:
        return issues
    priority = {"high": 0, "medium": 1, "low": 2, "info": 3}
    return sorted(
        issues,
        key=lambda issue: (
            priority.get(getattr(issue, "severity", "info"), 9),
            getattr(issue, "rule_id", ""),
            getattr(issue, "issue_id", ""),
        ),
    )[:limit]


def _comparison() -> str:
    return """# External drawing OCR comparison

| Capability | PDF native text | Windows OCR | PaddleOCR | Unlimited-OCR | General VLM |
| --- | --- | --- | --- | --- | --- |
| Title recognition | Recorded in `title_block.json` if extracted | See `windows_ocr.json` | Pending optional install | Experimental | Pending live vision test |
| Sheet number | Recorded in `title_block.json` if extracted | See `windows_ocr.json` | Pending optional install | Experimental | Pending live vision test |
| Chinese/English | Depends on source PDF text | Local Windows recognizer | Provider-dependent | Experimental | Provider-dependent |
| bbox | Yes for native PDF blocks | Yes | Yes when provider returns blocks | Not trusted unless grounding is proven | No trusted bbox |
| Confidence | Fixed parser confidence | No | Provider-dependent | Not trusted | Not trusted |
| Geometry use | Yes for extracted native text bboxes | Usable for text location, review required | Yes if bbox exists | No unless grounding is proven | No |
"""


if __name__ == "__main__":
    raise SystemExit(main())
