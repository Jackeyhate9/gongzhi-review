from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from dotenv import load_dotenv


ROOT = Path.cwd()
load_dotenv(ROOT / ".env")

from .adapters import build_uploaded_project, identify_file_type
from .cad import CadBridge, CadConfigurationError, CadExecutionError
from .cad.service import SUPPORTED_ARTIFACTS
from .competition import reset_competition_demo, run_competition_demo
from .evidence import attach_evidence_artifacts
from .health import build_health_report
from .llm import get_ai_service, get_provider_status
from .models import ProjectState
from .ocr import OCRService, is_ocr_sidecar
from .ocr.settings import OCRSettingsUpdate, save_ocr_settings
from .pipeline import run_demo_pipeline
from .report import render_docx_report, render_pdf_report, render_report
from .rules import load_rules, run_rules
from .ai.settings import ProviderSettingsUpdate, load_provider_settings, public_provider_settings, save_provider_settings
from .sample_data import build_real_format_sample_project
from .store import ProjectStore


DATA_DIR = ROOT / "data" / "demo_project"
RULES_DIR = ROOT / "rules"
OUTPUT_DIR = ROOT / "artifacts"
UPLOAD_DIR = OUTPUT_DIR / "uploads"
PROJECTS_DIR = OUTPUT_DIR / "projects"
STATE_FILE = OUTPUT_DIR / "project_state.json"
FRONTEND_DIST = ROOT / "frontend" / "dist"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
STORE = ProjectStore(PROJECTS_DIR, STATE_FILE)

app = FastAPI(title="Gongzhi Review")
app.mount("/data", StaticFiles(directory=ROOT / "data"), name="data")
app.mount("/artifacts", StaticFiles(directory=OUTPUT_DIR), name="artifacts")
if (FRONTEND_DIST / "assets").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")


class ReviewUpdate(BaseModel):
    review_status: str
    review_note: str | None = None


class ProjectCreate(BaseModel):
    name: str


class CadGenerateRequest(BaseModel):
    source: str
    output: str | None = None
    exports: list[str] = Field(default_factory=list)


class CadInspectRequest(BaseModel):
    artifact: str


def _save(state: ProjectState) -> None:
    STORE.save(state, active=True)


def _load_active_or_demo() -> ProjectState:
    state = STORE.load_active()
    if state:
        return state
    state, _, _ = run_demo_pipeline(DATA_DIR, RULES_DIR, OUTPUT_DIR)
    _save(state)
    return state


def _load_project_or_404(project_id: str) -> ProjectState:
    state = STORE.load(project_id)
    if not state:
        raise HTTPException(status_code=404, detail="Project not found")
    return state


def _report_stem(project_id: str) -> str:
    return "demo_report" if project_id == "demo-industrial-workshop" else f"{project_id}_report"


def _render_all_reports(state: ProjectState, rules) -> None:
    stem = _report_stem(state.project_id)
    render_report(state, rules, OUTPUT_DIR / f"{stem}.html")
    render_pdf_report(state, rules, OUTPUT_DIR / f"{stem}.pdf")
    render_docx_report(state, rules, OUTPUT_DIR / f"{stem}.docx")


def _run_review(state: ProjectState) -> ProjectState:
    rules = load_rules(RULES_DIR)
    state.issues = run_rules(state, rules)
    attach_evidence_artifacts(state, OUTPUT_DIR)
    _render_all_reports(state, rules)
    return state


@app.get("/", response_class=HTMLResponse)
def index():
    index_path = FRONTEND_DIST / "index.html"
    if index_path.exists():
        return HTMLResponse(index_path.read_text(encoding="utf-8"))
    return """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>Gongzhi Review</title></head>
<body><h1>Gongzhi Review</h1><p>Frontend build is missing. Run npm run build; the API is still available.</p></body></html>"""


@app.post("/api/demo/load")
def load_demo():
    state, rules, _ = run_demo_pipeline(DATA_DIR, RULES_DIR, OUTPUT_DIR)
    attach_evidence_artifacts(state, OUTPUT_DIR)
    _render_all_reports(state, rules)
    _save(state)
    return {"project_id": state.project_id, "issues": len(state.issues), "report_path": state.report_path}


@app.get("/api/provider")
def provider_status():
    return get_provider_status().model_dump()


@app.get("/api/cad/status")
def cad_status():
    return CadBridge().status()


@app.get("/api/cad/artifacts")
def cad_artifacts():
    return {"artifacts": CadBridge().list_artifacts()}


@app.get("/api/cad/artifacts/{artifact_path:path}")
def cad_artifact_file(artifact_path: str):
    try:
        path = CadBridge().resolve_artifact(artifact_path, SUPPORTED_ARTIFACTS, must_exist=True)
    except CadConfigurationError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return FileResponse(path, filename=path.name)


@app.post("/api/cad/generate")
def cad_generate(payload: CadGenerateRequest):
    try:
        return CadBridge().generate(payload.source, payload.output, payload.exports)
    except CadConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except CadExecutionError as exc:
        raise HTTPException(
            status_code=502,
            detail={"message": str(exc), "returncode": exc.returncode, "stdout": exc.stdout[-4000:], "stderr": exc.stderr[-4000:]},
        ) from exc


@app.post("/api/cad/inspect")
def cad_inspect(payload: CadInspectRequest):
    try:
        return CadBridge().inspect(payload.artifact)
    except CadConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except CadExecutionError as exc:
        raise HTTPException(
            status_code=502,
            detail={"message": str(exc), "returncode": exc.returncode, "stdout": exc.stdout[-4000:], "stderr": exc.stderr[-4000:]},
        ) from exc


@app.get("/api/provider/settings")
def provider_settings():
    return public_provider_settings()


@app.post("/api/provider/settings")
def update_provider_settings(update: ProviderSettingsUpdate):
    settings = save_provider_settings(update)
    return {"settings": public_provider_settings(settings), "status": get_provider_status().model_dump()}


@app.post("/api/provider/test")
def provider_connection_test():
    return get_ai_service().connection_test()


@app.get("/api/provider/logs")
def provider_logs(limit: int = 50):
    path = OUTPUT_DIR / "provider_calls.jsonl"
    if not path.exists():
        return {"logs": []}
    limit = max(1, min(limit, 200))
    lines = path.read_text(encoding="utf-8", errors="ignore").splitlines()[-limit:]
    logs = []
    for line in lines:
        try:
            logs.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return {"logs": logs}


@app.get("/api/provider/vision/status")
def provider_vision_status():
    path = OUTPUT_DIR / "ollama_vision_inventory.json"
    if not path.exists():
        return {"report_exists": False, "vision_capable_count": 0, "reason": "Run scripts/check_ollama_vision_capability.py to inspect installed Ollama models."}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"report_exists": True, "vision_capable_count": 0, "error": str(exc)}
    models = data.get("models") if isinstance(data.get("models"), list) else []
    return {
        "report_exists": True,
        "ok": bool(data.get("ok")),
        "model_count": data.get("model_count", len(models)),
        "vision_capable_count": data.get("vision_capable_count", 0),
        "vision_models": [item.get("name") for item in models if isinstance(item, dict) and item.get("vision_capable")],
        "checked_at": data.get("checked_at"),
    }


@app.get("/api/acceptance/status")
def acceptance_status():
    path = OUTPUT_DIR / "acceptance_audit.json"
    if not path.exists():
        return {
            "report_exists": False,
            "complete": False,
            "passed_count": 0,
            "failed_count": 0,
            "passed": [],
            "failed": [],
            "reason": "Run scripts/acceptance_audit.py to generate acceptance evidence.",
        }
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {
            "report_exists": True,
            "complete": False,
            "passed_count": 0,
            "failed_count": 0,
            "passed": [],
            "failed": [],
            "error": str(exc),
        }
    passed = data.get("passed") if isinstance(data.get("passed"), list) else []
    failed = data.get("failed") if isinstance(data.get("failed"), list) else []
    return {
        "report_exists": True,
        "complete": bool(data.get("complete")),
        "passed_count": len(passed),
        "failed_count": len(failed),
        "passed": [
            {
                "name": item.get("name"),
                "path": item.get("path"),
            }
            for item in passed
            if isinstance(item, dict)
        ],
        "failed": [
            {
                "name": item.get("name"),
                "path": item.get("path"),
                "reason": item.get("vision_error")
                or item.get("reason")
                or ("vision_capable_count=0" if item.get("name") == "ollama_installed_vision_model" else None),
            }
            for item in failed
            if isinstance(item, dict)
        ],
    }


@app.get("/api/system/self-check")
def system_self_check():
    return build_health_report(ROOT).model_dump()


@app.post("/api/competition/demo/run")
def competition_demo_run():
    try:
        return run_competition_demo(ROOT)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/competition/demo/reset")
def competition_demo_reset():
    return reset_competition_demo(ROOT)


@app.get("/api/ocr/status")
def ocr_status():
    return {"provider": OCRService().provider_name, "providers": OCRService().status()}


@app.post("/api/ocr/settings")
def update_ocr_settings(update: OCRSettingsUpdate):
    settings = save_ocr_settings(update)
    service = OCRService(settings.provider)
    return {"provider": settings.provider, "providers": service.status()}


@app.get("/api/ocr/unlimited/status")
def unlimited_ocr_status():
    path = OUTPUT_DIR / "unlimited_ocr_compat.json"
    if not path.exists():
        return {"available": False, "report_exists": False, "reason": "Run scripts/test_unlimited_ocr_compat.py to generate compatibility evidence."}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"available": False, "report_exists": True, "error": str(exc)}
    ollama = data.get("ollama") if isinstance(data.get("ollama"), dict) else {}
    service = data.get("openai_compatible_service") if isinstance(data.get("openai_compatible_service"), dict) else {}
    files = data.get("local_files") if isinstance(data.get("local_files"), dict) else {}
    return {
        "available": bool(ollama.get("compatible") or service.get("compatible")),
        "report_exists": True,
        "ollama_model_present": bool(ollama.get("model_present")),
        "ollama_compatible": bool(ollama.get("compatible")),
        "local_files_complete": bool(files.get("complete")),
        "service_configured": bool(service.get("configured")),
        "service_compatible": bool(service.get("compatible")),
        "auto_downloaded": bool(data.get("auto_downloaded")),
        "reason": ollama.get("reason") or service.get("reason"),
    }


@app.post("/api/samples/real/load")
def load_real_format_sample():
    state = build_real_format_sample_project(DATA_DIR.parent / "real_format_sample")
    state = _run_review(state)
    _save(state)
    parsers = sorted({obj.source.parser for obj in state.objects})
    return {
        "project_id": state.project_id,
        "drawings": len(state.drawings),
        "objects": len(state.objects),
        "issues": len(state.issues),
        "file_types": sorted({drawing.file_type for drawing in state.drawings}),
        "parsers": parsers,
        "report_path": state.report_path,
    }


@app.post("/api/projects")
def create_project(payload: ProjectCreate):
    project_id = f"project-{uuid4().hex[:8]}"
    state = ProjectState(project_id=project_id, name=payload.name)
    _save(state)
    return {"project_id": project_id, "name": payload.name}


@app.post("/api/projects/upload")
def upload_project(
    name: str = Form("Uploaded review project"),
    discipline: str = Form(""),
    files: list[UploadFile] = File(...),
):
    if not files:
        raise HTTPException(status_code=400, detail="No files uploaded")
    project_id = f"upload-{uuid4().hex[:8]}"
    target_dir = UPLOAD_DIR / project_id
    target_dir.mkdir(parents=True, exist_ok=True)
    saved: list[Path] = []
    for file in files:
        filename = Path(file.filename or "drawing").name
        path = target_dir / filename
        is_sidecar = is_ocr_sidecar(path)
        if not is_sidecar:
            try:
                identify_file_type(path)
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from exc
        with path.open("wb") as handle:
            shutil.copyfileobj(file.file, handle)
        if not is_sidecar:
            saved.append(path)
    if not saved:
        raise HTTPException(status_code=400, detail="No supported drawing files uploaded")
    state = build_uploaded_project(project_id, name, saved, discipline or None)
    state = _run_review(state)
    _save(state)
    return {"project_id": project_id, "drawings": len(state.drawings), "issues": len(state.issues), "report_path": state.report_path}


@app.get("/api/projects")
def projects():
    if not STORE.list():
        _save(_load_active_or_demo())
    return STORE.summaries()


@app.get("/api/projects/active")
def active_project():
    return json.loads(_load_active_or_demo().model_dump_json())


@app.get("/api/projects/{project_id}")
def project(project_id: str):
    return json.loads(_load_project_or_404(project_id).model_dump_json())


@app.get("/api/projects/{project_id}/report")
def report_file(project_id: str):
    return report_export(project_id, "html")


@app.get("/api/projects/{project_id}/report.{fmt}")
def report_export(project_id: str, fmt: str):
    state = _load_project_or_404(project_id)
    fmt = fmt.lower()
    if fmt not in {"html", "pdf", "docx"}:
        raise HTTPException(status_code=400, detail="Unsupported report format")
    stem = _report_stem(project_id)
    path = OUTPUT_DIR / f"{stem}.{fmt}"
    if not path.exists():
        rules = load_rules(RULES_DIR)
        _render_all_reports(state, rules)
        _save(state)
    media_types = {
        "html": "text/html",
        "pdf": "application/pdf",
        "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }
    return FileResponse(path, media_type=media_types[fmt], filename=path.name)


@app.get("/api/projects/{project_id}/drawings/{drawing_id}/file")
def drawing_file(project_id: str, drawing_id: str):
    state = _load_project_or_404(project_id)
    drawing = next((item for item in state.drawings if item.drawing_id == drawing_id), None)
    if not drawing:
        raise HTTPException(status_code=404, detail="Drawing not found")
    path = Path(drawing.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Drawing file not found")
    media_types = {
        "svg": "image/svg+xml",
        "png": "image/png",
        "jpg": "image/jpeg",
        "jpeg": "image/jpeg",
        "pdf": "application/pdf",
        "dxf": "text/plain",
        "ifc": "text/plain",
        "dwg": "application/octet-stream",
    }
    return FileResponse(path, media_type=media_types.get(drawing.file_type, "application/octet-stream"))


@app.patch("/api/projects/{project_id}/issues/{issue_id}")
def update_issue(project_id: str, issue_id: str, update: ReviewUpdate):
    state = _load_project_or_404(project_id)
    for issue in state.issues:
        if issue.issue_id == issue_id:
            if update.review_status not in {"pending", "confirmed", "rejected", "false_positive"}:
                raise HTTPException(status_code=400, detail="Invalid review status")
            issue.review_status = update.review_status  # type: ignore[assignment]
            issue.review_note = update.review_note
            rules = load_rules(RULES_DIR)
            _render_all_reports(state, rules)
            _save(state)
            return issue
    raise HTTPException(status_code=404, detail="Issue not found")


def main() -> None:
    import uvicorn

    uvicorn.run("gongzhi_review.web:app", host="127.0.0.1", port=int(os.getenv("GONGZHI_PORT", "8000")), reload=False)


if __name__ == "__main__":
    main()
