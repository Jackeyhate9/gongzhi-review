from __future__ import annotations

from fastapi.testclient import TestClient

from gongzhi_review.web import app


def test_unlimited_ocr_status_endpoint_returns_summary() -> None:
    client = TestClient(app)
    response = client.get("/api/ocr/unlimited/status")
    assert response.status_code == 200
    payload = response.json()
    assert "available" in payload
    assert "report_exists" in payload


def test_ocr_status_endpoint_includes_windows_provider() -> None:
    client = TestClient(app)
    response = client.get("/api/ocr/status")
    assert response.status_code == 200
    payload = response.json()
    providers = {item["provider"] for item in payload["providers"]}
    assert "windows-ocr" in providers


def test_provider_vision_status_endpoint_returns_inventory_summary() -> None:
    client = TestClient(app)
    response = client.get("/api/provider/vision/status")
    assert response.status_code == 200
    payload = response.json()
    assert "report_exists" in payload
    assert "vision_capable_count" in payload


def test_acceptance_status_endpoint_returns_audit_summary() -> None:
    client = TestClient(app)
    response = client.get("/api/acceptance/status")
    assert response.status_code == 200
    payload = response.json()
    assert "report_exists" in payload
    assert "complete" in payload
    assert "passed_count" in payload
    assert "failed_count" in payload
    assert "passed" in payload
    assert "failed" in payload


def test_cad_status_and_artifact_endpoints_are_available() -> None:
    client = TestClient(app)
    status = client.get("/api/cad/status")
    artifacts = client.get("/api/cad/artifacts")
    assert status.status_code == 200
    assert {"enabled", "ready", "checks", "artifact_dir", "source"} <= status.json().keys()
    assert artifacts.status_code == 200
    assert isinstance(artifacts.json()["artifacts"], list)
