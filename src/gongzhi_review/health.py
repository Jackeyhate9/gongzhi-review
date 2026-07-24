from __future__ import annotations

import json
import os
import shutil
import socket
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field


CheckState = Literal["available", "unavailable", "degraded", "checking"]


class HealthCheckItem(BaseModel):
    key: str
    label: str
    status: CheckState
    message: str = ""
    suggestion: str = ""
    elapsed_ms: int = 0
    details: dict[str, Any] = Field(default_factory=dict)


class HealthReport(BaseModel):
    mode: str
    generated_at: float
    overall: CheckState
    checks: list[HealthCheckItem]
    degradation_order: list[str]


def build_health_report(root: Path | None = None) -> HealthReport:
    started = time.perf_counter()
    root = root or Path.cwd()
    checks = [
        _check_backend(),
        _check_frontend(root),
        _check_database(root),
        _check_storage(root),
        _check_windows_ocr(),
        _check_ollama_service(),
        _check_ollama_model("unlimitedocrlocal:latest", "Unlimited-OCR"),
        _check_ollama_model("qwen3.6-35b-ts:latest", "Qwen text model"),
        _check_ollama_model("moondream:latest", "Moondream vision model"),
        _check_pdf_parse(),
        _check_dxf_parse(),
        _check_cad_bridge(root),
        _check_report_export(root),
        _check_disk_space(root),
        _check_runtime_mode(),
    ]
    statuses = {item.status for item in checks}
    if "unavailable" in statuses:
        overall: CheckState = "degraded"
    elif "degraded" in statuses:
        overall = "degraded"
    else:
        overall = "available"
    return HealthReport(
        mode=os.getenv("GONGZHI_MODE", "competition-demo"),
        generated_at=time.time(),
        overall=overall,
        checks=checks,
        degradation_order=[
            "Unlimited-OCR failed -> Windows OCR",
            "Moondream failed -> rule evidence only",
            "Qwen failed -> template explanation",
            "Ollama failed -> Mock provider",
            "Rule engine always runs",
        ],
    )


def _item(key: str, label: str, status: CheckState, started: float, message: str = "", suggestion: str = "", **details: Any) -> HealthCheckItem:
    return HealthCheckItem(
        key=key,
        label=label,
        status=status,
        message=message,
        suggestion=suggestion,
        elapsed_ms=round((time.perf_counter() - started) * 1000),
        details={key: value for key, value in details.items() if value is not None},
    )


def _check_backend() -> HealthCheckItem:
    started = time.perf_counter()
    return _item("backend", "后端服务", "available", started, "FastAPI process is serving this request.", "No action required.")


def _check_frontend(root: Path) -> HealthCheckItem:
    started = time.perf_counter()
    index = root / "frontend" / "dist" / "index.html"
    assets = root / "frontend" / "dist" / "assets"
    if index.exists() and assets.exists():
        return _item("frontend", "前端资源", "available", started, "Production frontend build is present.", "No action required.", index=str(index))
    return _item("frontend", "前端资源", "degraded", started, "Production frontend build is missing.", "Run npm run build before packaging.", index=str(index))


def _check_database(root: Path) -> HealthCheckItem:
    started = time.perf_counter()
    projects = root / "artifacts" / "projects"
    active = root / "artifacts" / "project_state.json"
    if projects.exists():
        return _item("database", "数据库", "available", started, "JSON project store is available.", "No action required.", projects=str(projects), active_exists=active.exists())
    return _item("database", "数据库", "degraded", started, "JSON project store does not exist yet.", "Load a demo or upload a project to initialize it.", projects=str(projects))


def _check_storage(root: Path) -> HealthCheckItem:
    started = time.perf_counter()
    required = [root / "artifacts", root / "artifacts" / "uploads", root / "artifacts" / "projects"]
    missing = [str(path) for path in required if not path.exists()]
    if not missing:
        return _item("storage", "存储目录", "available", started, "Artifact directories are writable.", "No action required.")
    for path in required:
        path.mkdir(parents=True, exist_ok=True)
    return _item("storage", "存储目录", "degraded", started, "Some storage directories were missing and have been created.", "Re-run self check.", missing=missing)


def _check_windows_ocr() -> HealthCheckItem:
    started = time.perf_counter()
    if os.name != "nt":
        return _item("windows_ocr", "Windows OCR", "unavailable", started, "Windows OCR is only available on Windows.", "Use Windows for the competition demo.")
    script = Path("scripts") / "windows_ocr.ps1"
    if script.exists():
        return _item("windows_ocr", "Windows OCR", "available", started, "Windows OCR bridge script is present.", "No action required.", script=str(script))
    return _item("windows_ocr", "Windows OCR", "unavailable", started, "Windows OCR bridge script is missing.", "Restore scripts/windows_ocr.ps1.")


def _check_ollama_service() -> HealthCheckItem:
    started = time.perf_counter()
    try:
        data = _ollama_tags()
    except Exception as exc:
        return _item("ollama", "Ollama 服务", "degraded", started, str(exc), "Start Ollama. The rule engine and Mock fallback still work.")
    return _item("ollama", "Ollama 服务", "available", started, "Ollama tags endpoint responded.", "No action required.", model_count=len(data))


def _check_ollama_model(name: str, label: str) -> HealthCheckItem:
    started = time.perf_counter()
    try:
        models = _ollama_tags()
    except Exception as exc:
        return _item(name.replace(":", "_"), label, "degraded", started, f"Ollama unavailable: {exc}", _model_suggestion(name))
    present = name in models or name.replace(":latest", "") in models
    if present:
        return _item(name.replace(":", "_"), label, "available", started, f"Model {name} is installed.", "No action required.", model=name)
    return _item(name.replace(":", "_"), label, "degraded", started, f"Model {name} is not installed.", _model_suggestion(name), model=name)


def _ollama_tags() -> list[str]:
    base_url = (os.getenv("OLLAMA_BASE_URL") or "http://127.0.0.1:11434").rstrip("/")
    with urllib.request.urlopen(f"{base_url}/api/tags", timeout=3) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return [item.get("name", "") for item in payload.get("models", [])]


def _model_suggestion(name: str) -> str:
    suggestions = {
        "unlimitedocrlocal:latest": "Place GGUF files under models/unlimited-ocr and run: ollama create unlimitedocrlocal -f models\\unlimited-ocr\\Modelfile. Fallback: Windows OCR.",
        "qwen3.6-35b-ts:latest": "Install or keep the Qwen text model in Ollama. Fallback: template/Mock explanation.",
        "moondream:latest": "Run: ollama pull moondream. Estimated disk: about 1.7 GB. Fallback: rule evidence only.",
    }
    return suggestions.get(name, "Install the model in Ollama or use Mock fallback.")


def _check_pdf_parse() -> HealthCheckItem:
    started = time.perf_counter()
    try:
        import fitz  # noqa: F401
    except Exception as exc:
        return _item("pdf_parse", "PDF 解析", "unavailable", started, str(exc), "Install PyMuPDF.")
    return _item("pdf_parse", "PDF 解析", "available", started, "PyMuPDF is importable.", "No action required.")


def _check_dxf_parse() -> HealthCheckItem:
    started = time.perf_counter()
    try:
        import ezdxf  # noqa: F401
    except Exception as exc:
        return _item("dxf_parse", "DXF 解析", "unavailable", started, str(exc), "Install ezdxf.")
    return _item("dxf_parse", "DXF 解析", "available", started, "ezdxf is importable.", "No action required.")


def _check_cad_bridge(root: Path) -> HealthCheckItem:
    started = time.perf_counter()
    from .cad import CadBridge, load_cad_settings

    status = CadBridge(load_cad_settings(root)).status()
    if status["ready"]:
        return _item(
            "text_to_cad",
            "Text-to-CAD",
            "available",
            started,
            f"CAD bridge is ready with Python {status['python_version']}.",
            "No action required.",
            **status,
        )
    if not status["enabled"]:
        return _item(
            "text_to_cad",
            "Text-to-CAD",
            "available",
            started,
            "Optional CAD bridge is disabled.",
            "Run scripts/setup_text_to_cad.ps1 and set CAD_ENABLED=true to enable it.",
            **status,
        )
    return _item(
        "text_to_cad",
        "Text-to-CAD",
        "degraded",
        started,
        status["reason"] or "CAD bridge is not ready.",
        "Run scripts/setup_text_to_cad.ps1, then restart the service.",
        **status,
    )


def _check_report_export(root: Path) -> HealthCheckItem:
    started = time.perf_counter()
    report = root / "artifacts" / "demo_report.html"
    if report.exists():
        return _item("report_export", "报告导出", "available", started, "At least one HTML report exists.", "No action required.", report=str(report))
    return _item("report_export", "报告导出", "degraded", started, "No generated report found yet.", "Load demo and export report.")


def _check_disk_space(root: Path) -> HealthCheckItem:
    started = time.perf_counter()
    usage = shutil.disk_usage(root)
    free_gb = usage.free / (1024**3)
    if free_gb >= 10:
        status: CheckState = "available"
        message = f"{free_gb:.1f} GiB free."
    elif free_gb >= 3:
        status = "degraded"
        message = f"{free_gb:.1f} GiB free; enough for demo, tight for model changes."
    else:
        status = "unavailable"
        message = f"{free_gb:.1f} GiB free; too low for reliable demo."
    return _item("disk_space", "可用磁盘空间", status, started, message, "Free at least 10 GiB before recording.", free_gb=round(free_gb, 2))


def _check_runtime_mode() -> HealthCheckItem:
    started = time.perf_counter()
    mode = os.getenv("GONGZHI_MODE", "competition-demo")
    return _item("runtime_mode", "当前运行模式", "available", started, f"Mode: {mode}", "Use competition-demo for recording.", mode=mode)


def port_available(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex((host, port)) != 0
