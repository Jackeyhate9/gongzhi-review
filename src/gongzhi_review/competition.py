from __future__ import annotations

import json
import os
import subprocess
import shutil
import time
from pathlib import Path
from typing import Any

from .adapters import build_uploaded_project
from .evidence import attach_evidence_artifacts
from .llm import get_ai_service
from .models import Issue, ProjectState
from .ocr import OCRService
from .report import render_docx_report, render_pdf_report, render_report
from .rules import load_rules, run_rules


def run_competition_demo(root: Path | None = None) -> dict[str, Any]:
    started = time.perf_counter()
    root = root or Path.cwd()
    data_dir = root / "data" / "external_test"
    artifact_dir = root / "artifacts" / "competition_demo"
    artifact_dir.mkdir(parents=True, exist_ok=True)
    pdf = _external_pdf(data_dir)
    source = _load_json(data_dir / "download.json") or _load_json(data_dir / "sources.json") or {"file": str(pdf)}
    _write_json(artifact_dir / "source.json", source)
    original_page = artifact_dir / "original_page.png"
    _render_first_page(pdf, original_page)

    state_started = time.perf_counter()
    state = build_uploaded_project("competition-demo", "工智审图比赛演示", [pdf], discipline="unknown")
    rules = load_rules(root / "rules")
    parse_ms = _elapsed_ms(state_started)

    ocr_timings: dict[str, int] = {}
    windows_blocks, windows_results = _timed_ocr("windows-ocr", pdf, ocr_timings)
    unlimited_blocks, unlimited_results = _timed_ocr("unlimited-ocr", pdf, ocr_timings)
    _write_json(artifact_dir / "windows_ocr.json", {"blocks": [item.model_dump(mode="json") for item in windows_blocks], "results": [item.model_dump(mode="json") for item in windows_results]})
    _write_json(artifact_dir / "unlimited_ocr.json", {"blocks": [item.model_dump(mode="json") for item in unlimited_blocks], "results": [item.model_dump(mode="json") for item in unlimited_results]})

    fused = _fused_ocr(state, windows_blocks, unlimited_blocks)
    _write_json(artifact_dir / "fused_ocr.json", fused)
    _write_json(artifact_dir / "title_block.json", {"drawings": [item.model_dump(mode="json") for item in state.drawings], "fused_candidates": fused["title_candidates"]})

    rule_started = time.perf_counter()
    state.issues = _limit_issues(run_rules(state, rules))
    rule_ms = _elapsed_ms(rule_started)

    ai_started = time.perf_counter()
    attach_evidence_artifacts(state, artifact_dir, ai_issue_limit=1)
    ai_ms = _elapsed_ms(ai_started)
    _write_json(artifact_dir / "issues.json", {"issues": [item.model_dump(mode="json") for item in state.issues]})
    _write_first_ai_artifacts(artifact_dir, state.issues)

    report_started = time.perf_counter()
    final_report = artifact_dir / "final_report.html"
    render_report(state, rules, final_report)
    render_pdf_report(state, rules, artifact_dir / "final_report.pdf")
    render_docx_report(state, rules, artifact_dir / "final_report.docx")
    report_ms = _elapsed_ms(report_started)

    timings = {
        "cold_start_ms": 0,
        "parse_ms": parse_ms,
        "windows_ocr_ms": ocr_timings.get("windows-ocr", 0),
        "unlimited_ocr_ms": ocr_timings.get("unlimited-ocr", 0),
        "rule_ms": rule_ms,
        "model_first_call_ms": ai_ms,
        "ai_ms": ai_ms,
        "report_ms": report_ms,
        "total_ms": _elapsed_ms(started),
        "process_memory_mb": _process_memory_mb(),
        "artifact_disk_free_gb": _disk_free_gb(artifact_dir),
    }
    _write_json(artifact_dir / "model_timings.json", timings)
    (artifact_dir / "comparison.html").write_text(_comparison_html(fused, timings), encoding="utf-8")
    return {
        "ok": True,
        "artifact_dir": str(artifact_dir),
        "source": source,
        "project": state.model_dump(mode="json"),
        "issues": len(state.issues),
        "timings": timings,
        "report": str(final_report),
        "comparison": str(artifact_dir / "comparison.html"),
    }


def reset_competition_demo(root: Path | None = None) -> dict[str, Any]:
    root = root or Path.cwd()
    artifact_dir = root / "artifacts" / "competition_demo"
    if artifact_dir.exists():
        shutil.rmtree(artifact_dir)
    artifact_dir.mkdir(parents=True, exist_ok=True)
    return {"ok": True, "artifact_dir": str(artifact_dir), "message": "Competition demo artifacts reset. Models and historical reports were not removed."}


def _external_pdf(data_dir: Path) -> Path:
    pdfs = sorted(data_dir.glob("*.pdf")) + sorted(data_dir.glob("*.PDF"))
    if not pdfs:
        raise FileNotFoundError("No external PDF found. Run scripts/download_external_test_drawing.py before freezing the demo.")
    return pdfs[0]


def _render_first_page(pdf: Path, output: Path) -> None:
    import fitz

    with fitz.open(pdf) as doc:
        if not doc.page_count:
            raise ValueError("External PDF has no pages")
        pixmap = doc[0].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
        pixmap.save(output)


def _timed_ocr(provider: str, pdf: Path, timings: dict[str, int]):
    started = time.perf_counter()
    blocks, results = OCRService(provider).extract(pdf, [0, 0, 100, 100])
    timings[provider] = _elapsed_ms(started)
    return blocks, results


def _fused_ocr(state: ProjectState, windows_blocks: list[Any], unlimited_blocks: list[Any]) -> dict[str, Any]:
    native_blocks = [
        {"source": "pdf_native", "text": obj.properties.get("text"), "bbox": obj.bbox}
        for obj in state.objects
        if obj.source.parser == "pymupdf_text" and isinstance(obj.properties, dict) and obj.properties.get("text")
    ]
    windows = [{"source": block.source, "text": block.text, "bbox": block.bbox, "confidence": block.confidence} for block in windows_blocks]
    unlimited = [{"source": block.source, "text": block.text, "bbox": block.bbox, "confidence": block.confidence} for block in unlimited_blocks]
    title_candidates = [
        item for item in native_blocks + windows + unlimited if item.get("text") and any(token in str(item["text"]).upper() for token in ["RINKER", "A101", "A102", "TITLE", "PLAN"])
    ][:20]
    return {
        "native": native_blocks,
        "windows_ocr": windows,
        "unlimited_ocr": unlimited,
        "title_candidates": title_candidates,
        "adopted_policy": "PDF native text first, Windows OCR for location, Unlimited-OCR for semantic supplement when bbox-like output is present.",
    }


def _limit_issues(issues: list[Issue]) -> list[Issue]:
    limit = int(os.getenv("COMPETITION_DEMO_MAX_ISSUES", "12"))
    priority = {"high": 0, "medium": 1, "low": 2, "info": 3}
    return sorted(issues, key=lambda issue: (priority.get(issue.severity, 9), issue.rule_id, issue.issue_id))[:limit]


def _write_first_ai_artifacts(artifact_dir: Path, issues: list[Issue]) -> None:
    issue = issues[0] if issues else None
    evidence = issue.evidence[0] if issue and issue.evidence else None
    _write_json(artifact_dir / "vision_verification.json", evidence.ai_verification if evidence else {"available": False})
    _write_json(artifact_dir / "text_explanation.json", issue.ai_explanation if issue else {"available": False})


def _comparison_html(fused: dict[str, Any], timings: dict[str, int]) -> str:
    rows = []
    for item in fused.get("title_candidates", [])[:30]:
        rows.append(
            "<tr>"
            f"<td>{_escape(item.get('source'))}</td>"
            f"<td>{_escape(item.get('text'))}</td>"
            f"<td>{_escape(item.get('bbox'))}</td>"
            "<td>title/sheet candidate</td>"
            "</tr>"
        )
    timing_rows = "".join(f"<tr><td>{_escape(key)}</td><td>{value} ms</td></tr>" for key, value in timings.items())
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <title>工智审图比赛演示 OCR 对比</title>
  <style>
    body {{ font-family: Microsoft YaHei, Segoe UI, Arial, sans-serif; margin: 32px; color: #111820; background: #f4f6f8; }}
    h1 {{ margin: 0 0 8px; }}
    section {{ margin-top: 24px; background: white; border: 1px solid #c3ccd6; padding: 16px; }}
    table {{ width: 100%; border-collapse: collapse; }}
    th, td {{ border-bottom: 1px solid #d8dee6; padding: 8px; text-align: left; vertical-align: top; }}
    th {{ background: #17202a; color: white; }}
    code {{ background: #eef3f7; padding: 2px 4px; }}
  </style>
</head>
<body>
  <h1>工智审图比赛演示 OCR 对比</h1>
  <p>最终采用策略：{_escape(fused.get("adopted_policy"))}</p>
  <section>
    <h2>字段一致性与冲突</h2>
    <p>PDF native text、Windows OCR、Unlimited-OCR 共同作为标题栏候选来源。坐标定位优先采用 PDF/Windows OCR；Unlimited-OCR 作为语义补充，只有可解析坐标时参与定位展示。</p>
    <table><thead><tr><th>来源</th><th>文本</th><th>坐标</th><th>最终用途</th></tr></thead><tbody>{''.join(rows)}</tbody></table>
  </section>
  <section>
    <h2>处理耗时</h2>
    <table><tbody>{timing_rows}</tbody></table>
  </section>
</body>
</html>"""


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def _elapsed_ms(started: float) -> int:
    return round((time.perf_counter() - started) * 1000)


def _disk_free_gb(path: Path) -> float:
    usage = shutil.disk_usage(path)
    return round(usage.free / (1024**3), 2)


def _process_memory_mb() -> float | None:
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes

        class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = PROCESS_MEMORY_COUNTERS()
        counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
        handle = ctypes.windll.kernel32.GetCurrentProcess()
        psapi = ctypes.WinDLL("Psapi.dll")
        ok = psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
        if not ok:
            return _process_memory_mb_via_powershell()
        return round(counters.WorkingSetSize / (1024**2), 2)
    except Exception:
        return _process_memory_mb_via_powershell()


def _process_memory_mb_via_powershell() -> float | None:
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-Command", f"(Get-Process -Id {os.getpid()}).WorkingSet64"],
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=5,
        )
        if result.returncode:
            return None
        return round(int(result.stdout.strip()) / (1024**2), 2)
    except Exception:
        return None


def _escape(value: Any) -> str:
    import html

    return html.escape("" if value is None else str(value))
