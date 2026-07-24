from __future__ import annotations

import json
import sys
import zipfile
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gongzhi_review.pipeline import run_demo_pipeline
from gongzhi_review.web import app


def _check_core_api() -> dict:
    from fastapi.testclient import TestClient

    client = TestClient(app)
    home = client.get("/")
    provider = client.get("/api/provider")
    cad_status = client.get("/api/cad/status")
    cad_artifacts = client.get("/api/cad/artifacts")
    demo = client.post("/api/demo/load")
    project_id = demo.json()["project_id"]
    project = client.get(f"/api/projects/{project_id}")
    projects = client.get("/api/projects")
    html_report = client.get(f"/api/projects/{project_id}/report")
    pdf_report = client.get(f"/api/projects/{project_id}/report.pdf")
    docx_report = client.get(f"/api/projects/{project_id}/report.docx")
    docx_valid = False
    if docx_report.status_code == 200:
        try:
            with zipfile.ZipFile(BytesIO(docx_report.content)) as zf:
                docx_valid = "Gongzhi Review" in zf.read("word/document.xml").decode("utf-8")
        except Exception:
            docx_valid = False
    drawing_id = project.json()["drawings"][0]["drawing_id"]
    drawing = client.get(f"/api/projects/{project_id}/drawings/{drawing_id}/file")
    issue_id = project.json()["issues"][0]["issue_id"]
    review = client.patch(
        f"/api/projects/{project_id}/issues/{issue_id}",
        json={"review_status": "confirmed", "review_note": "smoke test"},
    )
    try:
        import fitz

        pdf_doc = fitz.open()
        pdf_page = pdf_doc.new_page()
        pdf_page.insert_text((72, 72), "E-PLAN-001 Smoke PDF")
        pdf_bytes = pdf_doc.tobytes()
        pdf_doc.close()
    except Exception:
        pdf_bytes = b"%PDF-1.4\nsmoke\n"
    upload = client.post(
        "/api/projects/upload",
        data={"name": "Smoke PDF Upload", "discipline": "electrical"},
        files=[("files", ("electrical_smoke.pdf", pdf_bytes, "application/pdf"))],
    )
    metadata_upload = client.post(
        "/api/projects/upload",
        data={"name": "Smoke Unknown Metadata Upload"},
        files=[("files", ("factory_review.pdf", pdf_bytes, "application/pdf"))],
    )
    metadata_discipline = None
    metadata_sheet_number = None
    metadata_has_ai = False
    if metadata_upload.status_code == 200:
        metadata_project = client.get(f"/api/projects/{metadata_upload.json()['project_id']}").json()
        metadata_drawing = metadata_project["drawings"][0]
        metadata_discipline = metadata_drawing.get("discipline")
        metadata_sheet_number = metadata_drawing.get("sheet_number")
        metadata_has_ai = bool(metadata_drawing.get("ai_classification")) and bool(metadata_drawing.get("title_block"))
    ifc_upload = client.post(
        "/api/projects/upload",
        data={"name": "Smoke IFC Upload", "discipline": "unknown"},
        files=[("files", ("factory.ifc", b"ISO-10303-21;\nEND-ISO-10303-21;", "application/octet-stream"))],
    )
    try:
        from PIL import Image

        image_buffer = BytesIO()
        Image.new("RGB", (160, 90), "white").save(image_buffer, format="PNG")
        image_bytes = image_buffer.getvalue()
    except Exception:
        image_bytes = b"not-a-real-image"
    image_upload = client.post(
        "/api/projects/upload",
        data={"name": "Smoke Image Upload", "discipline": "architecture"},
        files=[("files", ("architecture_smoke.png", image_bytes, "image/png"))],
    )
    sidecar_upload = client.post(
        "/api/projects/upload",
        data={"name": "Smoke Image OCR Upload", "discipline": "architecture"},
        files=[
            ("files", ("architecture_ocr.png", image_bytes, "image/png")),
            (
                "files",
                (
                    "architecture_ocr.png.ocr.json",
                    json.dumps({"blocks": [{"text": "A-PLAN-001 Smoke OCR", "bbox": [1, 2, 120, 30], "confidence": 0.9}]}).encode("utf-8"),
                    "application/json",
                ),
            ),
        ],
    )
    sidecar_ocr_objects = 0
    if sidecar_upload.status_code == 200:
        sidecar_project = client.get(f"/api/projects/{sidecar_upload.json()['project_id']}").json()
        sidecar_ocr_objects = len([obj for obj in sidecar_project["objects"] if obj["source"]["parser"] == "sidecar_ocr"])
    dxf_status = 500
    dxf_objects = 0
    try:
        import ezdxf

        with TemporaryDirectory() as tmp:
            dxf_path = Path(tmp) / "structure_smoke.dxf"
            dxf_doc = ezdxf.new()
            dxf_msp = dxf_doc.modelspace()
            dxf_msp.add_line((0, 0), (1000, 0), dxfattribs={"layer": "GRID"})
            dxf_msp.add_text("S-PLAN-001", dxfattribs={"layer": "TEXT"}).set_placement((10, 10))
            dxf_doc.saveas(dxf_path)
            dxf_upload = client.post(
                "/api/projects/upload",
                data={"name": "Smoke DXF Upload", "discipline": "structure"},
                files=[("files", ("structure_smoke.dxf", dxf_path.read_bytes(), "application/dxf"))],
            )
            dxf_status = dxf_upload.status_code
            if dxf_status == 200:
                dxf_project = client.get(f"/api/projects/{dxf_upload.json()['project_id']}").json()
                dxf_objects = len([obj for obj in dxf_project["objects"] if obj["source"]["parser"] == "ezdxf_modelspace"])
    except Exception:
        pass
    real_sample = client.post("/api/samples/real/load")
    real_sample_payload = real_sample.json() if real_sample.status_code == 200 else {}
    client.post("/api/demo/load")
    provider_payload = provider.json() if provider.status_code == 200 else {}
    return {
        "home_status": home.status_code,
        "provider_status": provider.status_code,
        "cad_status": cad_status.status_code,
        "cad_ready": bool(cad_status.json().get("ready")) if cad_status.status_code == 200 else False,
        "cad_artifacts_status": cad_artifacts.status_code,
        "cad_artifact_count": len(cad_artifacts.json().get("artifacts", [])) if cad_artifacts.status_code == 200 else 0,
        "provider": provider_payload.get("provider"),
        "configured_provider": provider_payload.get("configured_provider"),
        "provider_fallback_used": provider_payload.get("fallback_used"),
        "demo_status": demo.status_code,
        "project_status": project.status_code,
        "projects_status": projects.status_code,
        "projects_count": len(projects.json()) if projects.status_code == 200 else 0,
        "html_report_status": html_report.status_code,
        "pdf_report_status": pdf_report.status_code,
        "pdf_report_valid": pdf_report.content.startswith(b"%PDF") if pdf_report.status_code == 200 else False,
        "docx_report_status": docx_report.status_code,
        "docx_report_valid": docx_valid,
        "drawing_status": drawing.status_code,
        "review_status": review.status_code,
        "upload_status": upload.status_code,
        "upload_issue_count": upload.json().get("issues", 0) if upload.status_code == 200 else 0,
        "metadata_upload_status": metadata_upload.status_code,
        "metadata_discipline": metadata_discipline,
        "metadata_sheet_number": metadata_sheet_number,
        "metadata_has_ai": metadata_has_ai,
        "ifc_upload_status": ifc_upload.status_code,
        "ifc_upload_issue_count": ifc_upload.json().get("issues", 0) if ifc_upload.status_code == 200 else 0,
        "image_upload_status": image_upload.status_code,
        "image_upload_issue_count": image_upload.json().get("issues", 0) if image_upload.status_code == 200 else 0,
        "sidecar_ocr_upload_status": sidecar_upload.status_code,
        "sidecar_ocr_objects": sidecar_ocr_objects,
        "dxf_upload_status": dxf_status,
        "dxf_extracted_objects": dxf_objects,
        "real_sample_status": real_sample.status_code,
        "real_sample_file_types": real_sample_payload.get("file_types", []),
        "real_sample_parsers": real_sample_payload.get("parsers", []),
        "real_sample_issues": real_sample_payload.get("issues", 0),
    }


def main() -> int:
    state, rules, report = run_demo_pipeline(ROOT / "data" / "demo_project", ROOT / "rules", ROOT / "artifacts")
    api = _check_core_api()
    expected = json.loads((ROOT / "data" / "demo_project" / "expected_issues.json").read_text(encoding="utf-8"))
    detected_rule_ids = {issue.rule_id for issue in state.issues}
    missing = [item for item in expected if item["must_detect"] and item["rule_id"] not in detected_rule_ids]
    precision = len([i for i in state.issues if i.evidence]) / max(len(state.issues), 1)
    recall = (len(expected) - len(missing)) / len(expected)
    smoke = {
        "drawings": len(state.drawings),
        "objects": len(state.objects),
        "rules": len(rules),
        "issues": len(state.issues),
        "expected": len(expected),
        "missing_required": missing,
        "precision": precision,
        "recall": recall,
        "report_exists": report.exists(),
        "pdf_report_exists": (ROOT / "artifacts" / "demo_report.pdf").exists(),
        "docx_report_exists": (ROOT / "artifacts" / "demo_report.docx").exists(),
        "api": api,
    }
    out = ROOT / "artifacts" / "smoke_report.json"
    out.write_text(json.dumps(smoke, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(smoke, ensure_ascii=False, indent=2))
    api_ok = all(
        api[key] == 200
        for key in [
            "home_status",
            "provider_status",
            "cad_status",
            "cad_artifacts_status",
            "demo_status",
            "project_status",
            "projects_status",
            "html_report_status",
            "pdf_report_status",
            "docx_report_status",
            "drawing_status",
            "review_status",
            "upload_status",
            "metadata_upload_status",
            "ifc_upload_status",
            "real_sample_status",
        ]
    ) and api["projects_count"] >= 1 and api["pdf_report_valid"] and api["docx_report_valid"] and api["upload_issue_count"] > 0 and api["metadata_has_ai"] and api["metadata_discipline"] == "electrical" and api["metadata_sheet_number"] == "E-PLAN-001" and api["ifc_upload_issue_count"] >= 3 and api["image_upload_status"] == 200 and api["sidecar_ocr_upload_status"] == 200 and api["sidecar_ocr_objects"] >= 1 and api["dxf_upload_status"] == 200 and api["dxf_extracted_objects"] >= 2 and {"pdf", "png", "dxf"} <= set(api["real_sample_file_types"]) and {"pymupdf_text", "pillow_image_metadata", "sidecar_ocr", "ezdxf_modelspace"} <= set(api["real_sample_parsers"]) and api["real_sample_issues"] >= 3
    if missing or len(rules) < 15 or not report.exists() or not smoke["pdf_report_exists"] or not smoke["docx_report_exists"] or recall < 1 or precision < 0.8 or not api_ok:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
