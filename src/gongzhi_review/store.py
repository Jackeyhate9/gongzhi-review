from __future__ import annotations

import json
from pathlib import Path

from .models import ProjectState


class ProjectStore:
    def __init__(self, root: Path, active_file: Path) -> None:
        self.root = root
        self.active_file = active_file
        self.root.mkdir(parents=True, exist_ok=True)

    def path_for(self, project_id: str) -> Path:
        safe = "".join(ch for ch in project_id if ch.isalnum() or ch in {"-", "_"})
        return self.root / f"{safe}.json"

    def save(self, state: ProjectState, *, active: bool = True) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        data = state.model_dump_json(indent=2)
        self.path_for(state.project_id).write_text(data, encoding="utf-8")
        if active:
            self.active_file.parent.mkdir(parents=True, exist_ok=True)
            try:
                self.active_file.write_text(data, encoding="utf-8")
            except OSError:
                # The per-project JSON above is authoritative. The active snapshot is
                # only a compatibility convenience and must not break upload/review
                # flows on Windows paths with transient encoding or file-handle issues.
                pass

    def load(self, project_id: str) -> ProjectState | None:
        path = self.path_for(project_id)
        if not path.exists():
            return None
        return ProjectState.model_validate_json(path.read_text(encoding="utf-8"))

    def load_active(self) -> ProjectState | None:
        if not self.active_file.exists():
            return None
        return ProjectState.model_validate_json(self.active_file.read_text(encoding="utf-8"))

    def list(self) -> list[ProjectState]:
        projects: list[ProjectState] = []
        for path in sorted(self.root.glob("*.json")):
            try:
                projects.append(ProjectState.model_validate_json(path.read_text(encoding="utf-8")))
            except Exception:
                continue
        projects.sort(key=lambda item: item.created_at, reverse=True)
        return projects

    def summaries(self) -> list[dict]:
        summaries = []
        for project in self.list():
            summaries.append(
                {
                    "project_id": project.project_id,
                    "name": project.name,
                    "created_at": project.created_at.isoformat(),
                    "drawing_count": len(project.drawings),
                    "issue_count": len(project.issues),
                    "review_status": "reviewed" if project.issues else "draft",
                    "report_path": project.report_path,
                }
            )
        return summaries
