from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def _enabled(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def _path(root: Path, value: str, default: str) -> Path:
    candidate = Path(value or default).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate
    return candidate.resolve()


@dataclass(frozen=True)
class CadSettings:
    enabled: bool
    skill_dir: Path
    python_executable: Path
    artifact_dir: Path
    timeout_seconds: int
    viewer_url: str | None


def load_cad_settings(root: Path | None = None) -> CadSettings:
    root = (root or Path.cwd()).resolve()
    load_dotenv(root / ".env", override=False)
    default_python = ".venv-cad/Scripts/python.exe" if os.name == "nt" else ".venv-cad/bin/python"
    timeout = max(10, min(int(os.getenv("CAD_TIMEOUT_SECONDS", "600")), 3600))
    return CadSettings(
        enabled=_enabled(os.getenv("CAD_ENABLED")),
        skill_dir=_path(root, os.getenv("CAD_SKILL_DIR", ""), ".tools/text-to-cad/skills/cad"),
        python_executable=_path(root, os.getenv("CAD_PYTHON_EXECUTABLE", ""), default_python),
        artifact_dir=_path(root, os.getenv("CAD_ARTIFACT_DIR", ""), "models/cad"),
        timeout_seconds=timeout,
        viewer_url=(os.getenv("CAD_VIEWER_URL") or "").strip() or None,
    )
