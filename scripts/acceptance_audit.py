from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    output = Path("artifacts") / "acceptance_audit.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    report = {
        "checks": [
            _check_file("local_ai_ocr_audit_doc", Path("docs/local-ai-ocr-audit.md")),
            _check_file("ocr_provider_doc", Path("docs/ocr-provider.md")),
            _check_file("vision_setup_doc", Path("docs/vision-model-setup.md")),
            _check_ocr_comparison(),
            _check_external_test(),
            _check_browser_verification(),
            _check_ollama_pipeline(),
            _check_ollama_vision_inventory(),
            _check_unlimited_ocr(),
            _check_file("competition_version_file", Path("VERSION")),
            _check_file("competition_changelog", Path("CHANGELOG.md")),
            _check_file("competition_release_scope", Path("docs/release-scope.md")),
            _check_file("competition_freeze_checklist", Path("docs/demo-freeze-checklist.md")),
            _check_file("windows_launcher_script", Path("scripts/run_desktop.py")),
            _check_file("windows_launcher_build_script", Path("scripts/build_windows_launcher.py")),
            _check_file("windows_packaging_doc", Path("docs/windows-packaging.md")),
            _check_file("demo_script_3min", Path("docs/demo-script-3min.md")),
            _check_file("demo_script_5min", Path("docs/demo-script-5min.md")),
            _check_file("judge_faq", Path("docs/judge-faq.md")),
            _check_file("live_demo_checklist", Path("docs/live-demo-checklist.md")),
            _check_file("performance_stability_doc", Path("docs/performance-stability.md")),
            _check_self_check_module(),
            _check_competition_demo_artifacts(),
            _check_launcher_boundary(),
        ]
    }
    report["passed"] = [item for item in report["checks"] if item["ok"]]
    report["failed"] = [item for item in report["checks"] if not item["ok"]]
    report["complete"] = len(report["failed"]) == 0
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {output}")
    return 0 if report["complete"] else 1


def _check_file(name: str, path: Path) -> dict[str, object]:
    return {"name": name, "ok": path.exists() and path.stat().st_size > 0, "path": str(path)}


def _json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def _check_ocr_comparison() -> dict[str, object]:
    path = Path("artifacts/ocr_comparison.json")
    data = _json(path)
    providers = {item.get("provider"): item for item in data.get("providers", [])}
    windows = providers.get("windows-ocr", {})
    return {
        "name": "real_local_ocr_provider",
        "ok": bool(windows.get("block_count", 0) > 0 and windows.get("has_bbox")),
        "path": str(path),
        "provider": "windows-ocr",
        "block_count": windows.get("block_count", 0),
    }


def _check_external_test() -> dict[str, object]:
    required = [
        "source.json",
        "download.json",
        "windows_ocr.json",
        "merged_ocr.json",
        "issues.json",
        "report.html",
        "comparison.md",
    ]
    root = Path("artifacts/external_test")
    missing = [name for name in required if not (root / name).exists()]
    windows = _json(root / "windows_ocr.json")
    return {
        "name": "external_public_drawing_blind_test",
        "ok": not missing and bool(windows.get("blocks")),
        "path": str(root),
        "missing": missing,
        "windows_ocr_blocks": len(windows.get("blocks", [])),
    }


def _check_browser_verification() -> dict[str, object]:
    path = Path("artifacts/browser_verification.json")
    data = _json(path)
    checks = data.get("checks") if isinstance(data.get("checks"), dict) else {}
    required = [
        "runtimeEvidenceRibbon",
        "acceptanceStatusVisible",
        "issueOverlayVisible",
        "evidencePreviewVisible",
        "ocrSourceVisible",
        "modelBoundaryVisible",
    ]
    missing = [name for name in required if not checks.get(name)]
    overlay = data.get("overlay") if isinstance(data.get("overlay"), dict) else {}
    evidence = data.get("evidence") if isinstance(data.get("evidence"), dict) else {}
    ops = data.get("ops") if isinstance(data.get("ops"), dict) else {}
    ok_geometry = bool(overlay.get("stageHasOverlay") and overlay.get("width", 0) > 10 and overlay.get("height", 0) > 10)
    ok_evidence = bool(str(evidence.get("src", "")).startswith("/artifacts/evidence/") and evidence.get("width", 0) > 100)
    ok_ops = bool(ops.get("width", 0) > 600 and ops.get("height", 0) > 40)
    return {
        "name": "browser_runtime_evidence_ui",
        "ok": bool(data.get("ok") and not missing and ok_geometry and ok_evidence and ok_ops),
        "path": str(path),
        "missing": missing,
        "url": data.get("url"),
        "screenshot": data.get("screenshot"),
        "overlay_ok": ok_geometry,
        "evidence_ok": ok_evidence,
        "ops_ok": ok_ops,
    }


def _check_ollama_pipeline() -> dict[str, object]:
    path = Path("artifacts/ollama_test_report.json")
    data = _json(path)
    text = data.get("text") if isinstance(data.get("text"), dict) else {}
    vision = data.get("vision") if isinstance(data.get("vision"), dict) else {}
    return {
        "name": "ollama_text_and_vision_pipeline",
        "ok": bool(text.get("ok") and vision.get("ok") and data.get("image_sent")),
        "path": str(path),
        "text_ok": bool(text.get("ok")),
        "vision_ok": bool(vision.get("ok")),
        "image_sent": bool(data.get("image_sent")),
        "vision_error": vision.get("error"),
    }


def _check_ollama_vision_inventory() -> dict[str, object]:
    path = Path("artifacts/ollama_vision_inventory.json")
    data = _json(path)
    return {
        "name": "ollama_installed_vision_model",
        "ok": bool(data.get("vision_capable_count", 0) > 0),
        "path": str(path),
        "model_count": data.get("model_count", 0),
        "vision_capable_count": data.get("vision_capable_count", 0),
    }


def _check_unlimited_ocr() -> dict[str, object]:
    path = Path("artifacts/unlimited_ocr_compat.json")
    data = _json(path)
    ollama = data.get("ollama") if isinstance(data.get("ollama"), dict) else {}
    service = data.get("openai_compatible_service") if isinstance(data.get("openai_compatible_service"), dict) else {}
    return {
        "name": "unlimited_ocr_compatibility",
        "ok": bool(ollama.get("compatible") or service.get("compatible")),
        "path": str(path),
        "ollama_model_present": bool(ollama.get("model_present")),
        "ollama_compatible": bool(ollama.get("compatible")),
        "service_configured": bool(service.get("configured")),
        "service_compatible": bool(service.get("compatible")),
        "auto_downloaded": bool(data.get("auto_downloaded")),
    }


def _check_self_check_module() -> dict[str, object]:
    sys.path.insert(0, str(Path("src").resolve()))
    try:
        from gongzhi_review.health import build_health_report

        report = build_health_report(Path.cwd())
        required = {
            "backend",
            "frontend",
            "database",
            "storage",
            "windows_ocr",
            "ollama",
            "unlimitedocrlocal_latest",
            "qwen3.6-35b-ts_latest",
            "moondream_latest",
            "pdf_parse",
            "dxf_parse",
            "report_export",
            "disk_space",
            "runtime_mode",
        }
        keys = {item.key for item in report.checks}
        missing = sorted(required - keys)
        return {
            "name": "competition_system_self_check",
            "ok": not missing and report.overall in {"available", "degraded", "unavailable"},
            "missing": missing,
            "overall": report.overall,
            "check_count": len(report.checks),
        }
    except Exception as exc:
        return {"name": "competition_system_self_check", "ok": False, "error": str(exc)}


def _check_competition_demo_artifacts() -> dict[str, object]:
    root = Path("artifacts/competition_demo")
    required = [
        "source.json",
        "original_page.png",
        "windows_ocr.json",
        "unlimited_ocr.json",
        "fused_ocr.json",
        "title_block.json",
        "issues.json",
        "vision_verification.json",
        "text_explanation.json",
        "model_timings.json",
        "final_report.html",
        "comparison.html",
    ]
    missing = [name for name in required if not (root / name).exists()]
    issues = _json(root / "issues.json")
    timings = _json(root / "model_timings.json")
    performance_keys = {"model_first_call_ms", "windows_ocr_ms", "unlimited_ocr_ms", "rule_ms", "report_ms", "process_memory_mb", "artifact_disk_free_gb"}
    missing_perf = sorted(key for key in performance_keys if key not in timings)
    return {
        "name": "competition_demo_artifacts",
        "ok": not missing and not missing_perf and bool(issues.get("issues")),
        "path": str(root),
        "missing": missing,
        "missing_performance_keys": missing_perf,
        "issue_count": len(issues.get("issues", [])),
    }


def _check_launcher_boundary() -> dict[str, object]:
    dist = Path("dist/launcher")
    forbidden = list(dist.rglob("*.gguf")) if dist.exists() else []
    return {
        "name": "launcher_model_boundary",
        "ok": not forbidden,
        "path": str(dist),
        "forbidden_model_files": [str(path) for path in forbidden],
        "exe_exists": (dist / "GongzhiReviewLauncher.exe").exists(),
    }


if __name__ == "__main__":
    raise SystemExit(main())
