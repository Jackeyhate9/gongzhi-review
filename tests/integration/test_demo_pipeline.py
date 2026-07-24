from pathlib import Path

from gongzhi_review.pipeline import run_demo_pipeline


def test_demo_pipeline_detects_required_issues(tmp_path: Path):
    artifacts = tmp_path / "artifacts"
    state, rules, report = run_demo_pipeline(tmp_path / "data", Path("rules"), artifacts)
    assert len(state.drawings) == 3
    assert len(rules) >= 15
    assert len(state.issues) >= 8
    assert all(issue.evidence for issue in state.issues)
    rule_ids = {issue.rule_id for issue in state.issues}
    expected = {
        "DEMO-QUALITY-SHEET-NUMBER-001",
        "DEMO-COORD-GRID-001",
        "DEMO-COORD-OPENING-001",
        "DEMO-COORD-COLUMN-DOOR-001",
        "DEMO-COORD-ELEC-DOOR-001",
        "DEMO-ELEC-EQUIP-ID-001",
        "DEMO-ELEC-EQUIP-MODEL-001",
        "DEMO-COORD-ELEVATION-001",
    }
    assert expected <= rule_ids
    assert report.exists()
    assert (artifacts / "demo_report.pdf").exists()
    assert (artifacts / "demo_report.docx").exists()
    evidence_files = [Path(evidence.file) for issue in state.issues for evidence in issue.evidence]
    assert evidence_files
    assert all(path.exists() and path.suffix == ".svg" for path in evidence_files)
    region_files = [Path(evidence.region_file or "") for issue in state.issues for evidence in issue.evidence]
    assert region_files
    assert all(path.exists() and path.suffix in {".svg", ".png"} for path in region_files)
    assert all(issue.ai_explanation for issue in state.issues)
    assert all(evidence.ai_verification for issue in state.issues for evidence in issue.evidence)
    assert {evidence.ai_verification["verdict"] for issue in state.issues for evidence in issue.evidence} <= {
        "supports_issue",
        "contradicts_issue",
        "uncertain",
    }
