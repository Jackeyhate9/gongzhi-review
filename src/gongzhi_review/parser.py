from __future__ import annotations

import json
import re
from pathlib import Path

from .models import Drawing, EngineeringObject, ProjectState


METADATA_RE = re.compile(r'<script id="gongzhi-demo-objects" type="application/json">(.*?)</script>', re.S)


def parse_demo_svg(path: Path) -> list[EngineeringObject]:
    text = path.read_text(encoding="utf-8")
    match = METADATA_RE.search(text)
    if not match:
        return []
    raw = json.loads(match.group(1))
    return [EngineeringObject.model_validate(item) for item in raw]


def load_demo_project(root: Path) -> ProjectState:
    manifest = json.loads((root / "project_manifest.json").read_text(encoding="utf-8"))
    drawings = [Drawing.model_validate(item | {"file_path": str((root / item["file_path"]).as_posix())}) for item in manifest["drawings"]]
    objects: list[EngineeringObject] = []
    for drawing in drawings:
        if drawing.file_type == "svg":
            objects.extend(parse_demo_svg(Path(drawing.file_path)))
    return ProjectState(project_id=manifest["project_id"], name=manifest["name"], drawings=drawings, objects=objects)

