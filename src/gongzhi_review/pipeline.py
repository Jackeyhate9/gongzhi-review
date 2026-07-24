from __future__ import annotations

from pathlib import Path

from .demo_data import build_demo_project
from .evidence import attach_evidence_artifacts
from .parser import load_demo_project
from .report import render_docx_report, render_pdf_report, render_report
from .rules import load_rules, run_rules


def run_demo_pipeline(data_dir: Path, rules_dir: Path, output_dir: Path):
    build_demo_project(data_dir)
    state = load_demo_project(data_dir)
    rules = load_rules(rules_dir)
    state.issues = run_rules(state, rules)
    attach_evidence_artifacts(state, output_dir)
    report_path = render_report(state, rules, output_dir / "demo_report.html")
    render_pdf_report(state, rules, output_dir / "demo_report.pdf")
    render_docx_report(state, rules, output_dir / "demo_report.docx")
    return state, rules, report_path
