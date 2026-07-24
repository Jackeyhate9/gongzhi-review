import json
import zipfile
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from gongzhi_review.demo_data import build_demo_project
from gongzhi_review.web import app


def test_upload_svg_project_runs_review(tmp_path: Path):
    demo_root = tmp_path / "demo"
    build_demo_project(demo_root)
    svg = demo_root / "architecture" / "architecture_plan.svg"

    client = TestClient(app)
    with svg.open("rb") as handle:
        response = client.post(
            "/api/projects/upload",
            data={"name": "Uploaded SVG Project", "discipline": "architecture"},
            files=[("files", ("architecture_plan.svg", handle, "image/svg+xml"))],
        )

    assert response.status_code == 200
    payload = response.json()
    assert payload["drawings"] == 1
    project = client.get(f"/api/projects/{payload['project_id']}").json()
    assert project["drawings"][0]["discipline"] == "architecture"
    assert len(project["objects"]) > 1
    projects = client.get("/api/projects").json()
    assert any(item["project_id"] == payload["project_id"] for item in projects)


def test_upload_pdf_extracts_text(tmp_path: Path):
    import fitz

    pdf = tmp_path / "electrical_upload.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "E-PLAN-001 electrical plan")
    doc.save(pdf)
    doc.close()

    client = TestClient(app)
    with pdf.open("rb") as handle:
        response = client.post(
            "/api/projects/upload",
            data={"name": "Uploaded PDF Project", "discipline": "electrical"},
            files=[("files", ("electrical_upload.pdf", handle, "application/pdf"))],
        )

    assert response.status_code == 200
    payload = response.json()
    project = client.get(f"/api/projects/{payload['project_id']}").json()
    assert project["drawings"][0]["file_type"] == "pdf"
    assert project["objects"][0]["source"]["parser"] == "pymupdf_text"
    assert "E-PLAN-001" in project["objects"][0]["properties"]["text"]


def test_upload_unknown_pdf_uses_ai_metadata_enrichment(tmp_path: Path):
    import fitz

    pdf = tmp_path / "factory_review.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "E-PLAN-001 electrical plan scale 1:100")
    doc.save(pdf)
    doc.close()

    client = TestClient(app)
    with pdf.open("rb") as handle:
        response = client.post(
            "/api/projects/upload",
            data={"name": "Unknown PDF Project"},
            files=[("files", ("factory_review.pdf", handle, "application/pdf"))],
        )

    assert response.status_code == 200
    payload = response.json()
    project = client.get(f"/api/projects/{payload['project_id']}").json()
    drawing = project["drawings"][0]
    assert drawing["discipline"] == "electrical"
    assert drawing["sheet_number"] == "E-PLAN-001"
    assert drawing["ai_classification"]["discipline"] == "electrical"
    assert drawing["title_block"]["sheet_number"] == "E-PLAN-001"


def test_upload_image_reads_dimensions(tmp_path: Path):
    image_path = tmp_path / "architecture_upload.png"
    Image.new("RGB", (320, 180), "white").save(image_path)

    client = TestClient(app)
    with image_path.open("rb") as handle:
        response = client.post(
            "/api/projects/upload",
            data={"name": "Uploaded Image Project", "discipline": "architecture"},
            files=[("files", ("architecture_upload.png", handle, "image/png"))],
        )

    assert response.status_code == 200
    payload = response.json()
    project = client.get(f"/api/projects/{payload['project_id']}").json()
    assert project["objects"][0]["source"]["parser"] == "pillow_image_metadata"
    assert project["objects"][0]["properties"]["width"] == 320


def test_upload_image_with_ocr_sidecar_extracts_text(tmp_path: Path):
    image_path = tmp_path / "architecture_upload.png"
    Image.new("RGB", (320, 180), "white").save(image_path)
    sidecar = tmp_path / "architecture_upload.png.ocr.json"
    sidecar.write_text(
        json.dumps({"blocks": [{"text": "A-PLAN-001 architecture plan", "bbox": [10, 20, 180, 40], "confidence": 0.91}]}),
        encoding="utf-8",
    )

    client = TestClient(app)
    with image_path.open("rb") as image_handle, sidecar.open("rb") as sidecar_handle:
        response = client.post(
            "/api/projects/upload",
            data={"name": "Uploaded Image OCR Project", "discipline": "architecture"},
            files=[
                ("files", ("architecture_upload.png", image_handle, "image/png")),
                ("files", ("architecture_upload.png.ocr.json", sidecar_handle, "application/json")),
            ],
        )

    assert response.status_code == 200
    payload = response.json()
    project = client.get(f"/api/projects/{payload['project_id']}").json()
    assert any(obj["source"]["parser"] == "sidecar_ocr" for obj in project["objects"])
    assert any("A-PLAN-001" in obj.get("properties", {}).get("text", "") for obj in project["objects"])


def test_upload_dxf_extracts_entities(tmp_path: Path):
    import ezdxf

    dxf = tmp_path / "structure_upload.dxf"
    doc = ezdxf.new()
    msp = doc.modelspace()
    msp.add_line((0, 0), (1000, 0), dxfattribs={"layer": "GRID"})
    msp.add_text("S-PLAN-001", dxfattribs={"layer": "TEXT"}).set_placement((10, 10))
    doc.saveas(dxf)

    client = TestClient(app)
    with dxf.open("rb") as handle:
        response = client.post(
            "/api/projects/upload",
            data={"name": "Uploaded DXF Project", "discipline": "structure"},
            files=[("files", ("structure_upload.dxf", handle, "application/dxf"))],
        )

    assert response.status_code == 200
    payload = response.json()
    project = client.get(f"/api/projects/{payload['project_id']}").json()
    parsers = {obj["source"]["parser"] for obj in project["objects"]}
    object_types = {obj["object_type"] for obj in project["objects"]}
    assert "ezdxf_modelspace" in parsers
    assert {"grid", "text"} <= object_types


def test_upload_ifc_runs_three_basic_quality_checks(tmp_path: Path):
    ifc = tmp_path / "factory.ifc"
    ifc.write_text("ISO-10303-21;\nHEADER;\nENDSEC;\nDATA;\nENDSEC;\nEND-ISO-10303-21;", encoding="utf-8")

    client = TestClient(app)
    with ifc.open("rb") as handle:
        response = client.post(
            "/api/projects/upload",
            data={"name": "IFC Upload Project", "discipline": "unknown"},
            files=[("files", ("factory.ifc", handle, "application/octet-stream"))],
        )

    assert response.status_code == 200
    payload = response.json()
    project = client.get(f"/api/projects/{payload['project_id']}").json()
    rule_ids = {issue["rule_id"] for issue in project["issues"]}
    assert {"DEMO-IFC-PROJECT-001", "DEMO-IFC-SPATIAL-001", "DEMO-IFC-COMPONENT-001"} <= rule_ids


def test_real_format_sample_runs_full_review():
    client = TestClient(app)
    response = client.post("/api/samples/real/load")

    assert response.status_code == 200
    payload = response.json()
    assert {"pdf", "png", "dxf"} <= set(payload["file_types"])
    assert {"pymupdf_text", "pillow_image_metadata", "sidecar_ocr", "ezdxf_modelspace"} <= set(payload["parsers"])
    assert payload["drawings"] == 3
    assert payload["objects"] >= 6
    assert payload["issues"] >= 3
    project = client.get(f"/api/projects/{payload['project_id']}").json()
    assert any(drawing["ai_classification"] for drawing in project["drawings"])
    assert any(drawing["title_block"] for drawing in project["drawings"])
    assert any(issue["evidence"][0].get("region_file") for issue in project["issues"] if issue["evidence"])
    report = client.get(f"/api/projects/{payload['project_id']}/report")
    assert report.status_code == 200
    assert "AI 辅助审图报告" in report.text


def test_demo_report_exports_html_pdf_and_docx():
    client = TestClient(app)
    provider = client.get("/api/provider")
    assert provider.status_code == 200
    payload = provider.json()
    assert payload["provider"] in {"mock", "openai", "ollama"}
    assert payload["configured_provider"] in {"mock", "openai", "ollama"}
    assert isinstance(payload["fallback_used"], bool)
    provider_test = client.post("/api/provider/test")
    assert provider_test.status_code == 200
    provider_test_payload = provider_test.json()
    assert provider_test_payload["ok"] is True
    assert provider_test_payload["text_provider"] in {"mock", "openai", "ollama"}
    assert provider_test_payload["vision_provider"] in {"mock", "openai", "ollama"}
    settings_response = client.get("/api/provider/settings")
    assert settings_response.status_code == 200
    assert "openai_api_key" not in settings_response.json()
    update_settings = client.post(
        "/api/provider/settings",
        json={"text_provider": "mock", "vision_provider": "mock", "openai_api_key": "secret-for-test"},
    )
    assert update_settings.status_code == 200
    assert update_settings.json()["settings"]["openai_api_key_configured"] is True
    assert "openai_api_key" not in update_settings.json()["settings"]
    reset_settings = client.post("/api/provider/settings", json={"text_provider": "mock", "vision_provider": "mock", "clear_openai_api_key": True})
    assert reset_settings.status_code == 200
    assert reset_settings.json()["settings"]["openai_api_key_configured"] is False
    logs_response = client.get("/api/provider/logs")
    assert logs_response.status_code == 200
    assert isinstance(logs_response.json()["logs"], list)

    demo = client.post("/api/demo/load")
    assert demo.status_code == 200
    project_id = demo.json()["project_id"]

    html = client.get(f"/api/projects/{project_id}/report")
    assert html.status_code == 200
    assert "Gongzhi Review" in html.text

    pdf = client.get(f"/api/projects/{project_id}/report.pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    import fitz

    pdf_doc = fitz.open(stream=pdf.content, filetype="pdf")
    assert pdf_doc.page_count >= 1
    assert "Gongzhi Review" in pdf_doc[0].get_text().replace("\xa0", " ")
    pdf_doc.close()

    docx = client.get(f"/api/projects/{project_id}/report.docx")
    assert docx.status_code == 200
    with zipfile.ZipFile(BytesIO(docx.content)) as zf:
        document_xml = zf.read("word/document.xml").decode("utf-8")
    assert "Gongzhi Review" in document_xml
