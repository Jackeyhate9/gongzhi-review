from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from gongzhi_review.cad import CadBridge, CadConfigurationError, CadSettings


def _settings(tmp_path: Path, *, enabled: bool = True) -> CadSettings:
    skill = tmp_path / "skill"
    (skill / "scripts" / "step").mkdir(parents=True)
    (skill / "scripts" / "inspect").mkdir(parents=True)
    python = tmp_path / "python.exe"
    python.touch()
    return CadSettings(enabled, skill, python, tmp_path / "models", 30, "http://127.0.0.1:4173/")


def test_cad_paths_cannot_escape_artifact_root(tmp_path: Path) -> None:
    bridge = CadBridge(_settings(tmp_path))
    with pytest.raises(CadConfigurationError, match="escapes"):
        bridge.resolve_artifact("../outside.step", {".step"}, must_exist=False)


def test_cad_artifact_listing_and_viewer_links(tmp_path: Path) -> None:
    settings = _settings(tmp_path)
    settings.artifact_dir.mkdir()
    (settings.artifact_dir / "bracket.step").write_bytes(b"STEP")
    bridge = CadBridge(settings)
    artifacts = bridge.list_artifacts()
    assert artifacts[0]["path"] == "bracket.step"
    assert artifacts[0]["viewer_url"].endswith("?file=bracket.step")


def test_cad_status_reports_ready_runtime(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    bridge = CadBridge(_settings(tmp_path))
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args[0], 0, "3.12.11\n", ""),
    )
    status = bridge.status()
    assert status["ready"] is True
    assert status["python_version"] == "3.12.11"
