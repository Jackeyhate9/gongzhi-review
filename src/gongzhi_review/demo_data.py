from __future__ import annotations

import json
from pathlib import Path

from .models import Drawing, EngineeringObject, Geometry, SourceRef


PROJECT_ID = "demo-industrial-workshop"


def _obj(
    drawing_id: str,
    discipline: str,
    object_type: str,
    label: str | None,
    bbox: list[float],
    **properties: object,
) -> dict:
    return {
        "object_id": f"{drawing_id}-{object_type}-{label or len(str(bbox))}".replace(" ", "-"),
        "project_id": PROJECT_ID,
        "drawing_id": drawing_id,
        "discipline": discipline,
        "object_type": object_type,
        "label": label,
        "geometry": {"type": "bbox", "coordinates": bbox},
        "bbox": bbox,
        "level": "1F",
        "elevation": float(properties.pop("elevation", 0.0)),
        "dimensions": properties.pop("dimensions", {}),
        "properties": properties,
        "source": {
            "file": "",
            "page": 1,
            "layer": discipline,
            "parser": "demo_svg_metadata",
            "confidence": 1.0,
        },
    }


def _svg(title: str, objects: list[dict]) -> str:
    shapes = []
    colors = {
        "grid": "#9ca3af",
        "wall": "#111827",
        "column": "#475569",
        "door": "#2563eb",
        "opening": "#059669",
        "equipment": "#dc2626",
        "room": "#f8fafc",
    }
    for item in objects:
        x1, y1, x2, y2 = item["bbox"]
        color = colors.get(item["object_type"], "#334155")
        fill = "none" if item["object_type"] in {"grid", "wall", "door", "opening"} else color
        shapes.append(
            f'<rect x="{x1}" y="{y1}" width="{x2-x1}" height="{y2-y1}" '
            f'fill="{fill}" stroke="{color}" stroke-width="2" opacity="0.9"/>'
        )
        if item.get("label"):
            shapes.append(f'<text x="{x1 + 3}" y="{max(y1 - 4, 12)}" font-size="12">{item["label"]}</text>')
    metadata = json.dumps(objects, ensure_ascii=False)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="620" viewBox="0 0 900 620">
<rect width="900" height="620" fill="#ffffff"/>
<text x="28" y="32" font-size="22" font-family="Arial">{title}</text>
{''.join(shapes)}
<script id="gongzhi-demo-objects" type="application/json">{metadata}</script>
</svg>
"""


def build_demo_project(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    for folder in ["architecture", "structure", "electrical"]:
        (root / folder).mkdir(parents=True, exist_ok=True)

    arch = [
        _obj("A-PLAN-001", "architecture", "grid", "A", [100, 80, 110, 520]),
        _obj("A-PLAN-001", "architecture", "grid", "B", [380, 80, 390, 520]),
        _obj("A-PLAN-001", "architecture", "grid", "C", [660, 80, 670, 520]),
        _obj("A-PLAN-001", "architecture", "wall", "W1", [90, 90, 680, 120], material="concrete"),
        _obj("A-PLAN-001", "architecture", "wall", "W2", [90, 500, 680, 530], material="concrete"),
        _obj("A-PLAN-001", "architecture", "door", "D-101", [250, 500, 325, 530], swing_bbox=[250, 430, 340, 530], width=750),
        _obj("A-PLAN-001", "architecture", "opening", "OP-1", [500, 90, 560, 120], width=600, height=400),
        _obj("A-PLAN-001", "architecture", "room", "配电间", [405, 130, 650, 490]),
        _obj("A-PLAN-001", "architecture", "text", "比例 1:100", [710, 500, 800, 520]),
        _obj("A-PLAN-001", "architecture", "text", "版本 A", [710, 530, 800, 550]),
    ]
    struct = [
        _obj("S-PLAN-001", "structure", "grid", "A", [100, 80, 110, 520]),
        _obj("S-PLAN-001", "structure", "grid", "B1", [380, 80, 390, 520]),
        _obj("S-PLAN-001", "structure", "grid", "C", [660, 80, 670, 520]),
        _obj("S-PLAN-001", "structure", "column", "KZ-1", [260, 492, 330, 555], material="C30", elevation=0.0),
        _obj("S-PLAN-001", "structure", "column", "KZ-2", [505, 210, 555, 260], material="C30", elevation=0.3),
        _obj("S-PLAN-001", "structure", "opening", "OP-2", [610, 90, 660, 120], width=500, height=400),
        _obj("S-PLAN-001", "structure", "text", "结构平面图", [710, 470, 820, 490]),
        _obj("S-PLAN-001", "structure", "text", "S-PLAN-001", [710, 500, 820, 520]),
        _obj("S-PLAN-001", "structure", "text", "比例 1:100", [710, 530, 820, 550]),
        _obj("S-PLAN-001", "structure", "text", "版本 A", [710, 560, 820, 580]),
    ]
    elec = [
        _obj("E-PLAN-001", "electrical", "grid", "A", [100, 80, 110, 520]),
        _obj("E-PLAN-001", "electrical", "grid", "B", [380, 80, 390, 520]),
        _obj("E-PLAN-001", "electrical", "grid", "C", [660, 80, 670, 520]),
        _obj("E-PLAN-001", "electrical", "equipment", "DB-1", [275, 455, 320, 500], model="PXTR", install_height=1.4, equipment_type="distribution_box"),
        _obj("E-PLAN-001", "electrical", "equipment", "M-1", [420, 210, 455, 245], model="", install_height=1.2, equipment_type="motor"),
        _obj("E-PLAN-001", "electrical", "equipment", "M-1", [505, 220, 540, 255], model="MTR-22", install_height=1.2, equipment_type="motor"),
        _obj("E-PLAN-001", "electrical", "opening", "EO-1", [505, 210, 555, 260], width=500, height=400),
        _obj("E-PLAN-001", "electrical", "text", "电气平面图", [710, 470, 820, 490]),
        _obj("E-PLAN-001", "electrical", "text", "E-PLAN-001", [710, 500, 820, 520]),
        _obj("E-PLAN-001", "electrical", "text", "比例 1:100", [710, 530, 820, 550]),
        _obj("E-PLAN-001", "electrical", "text", "版本 A", [710, 560, 820, 580]),
    ]

    files = {
        "architecture/architecture_plan.svg": ("工业厂房建筑平面图", arch),
        "structure/structure_plan.svg": ("工业厂房结构平面图", struct),
        "electrical/electrical_plan.svg": ("工业厂房电气平面图", elec),
    }
    for rel, (title, objects) in files.items():
        path = root / rel
        for item in objects:
            item["source"]["file"] = str(path.as_posix())
        path.write_text(_svg(title, objects), encoding="utf-8")

    manifest = {
        "project_id": PROJECT_ID,
        "name": "工业厂房三专业审图 Demo",
        "drawings": [
            {
                "drawing_id": "A-PLAN-001",
                "project_id": PROJECT_ID,
                "discipline": "architecture",
                "title": "工业厂房建筑平面图",
                "sheet_number": None,
                "file_type": "svg",
                "file_path": "architecture/architecture_plan.svg",
                "scale": "1:100",
                "version": "A",
                "level": "1F",
            },
            {
                "drawing_id": "S-PLAN-001",
                "project_id": PROJECT_ID,
                "discipline": "structure",
                "title": "工业厂房结构平面图",
                "sheet_number": "S-PLAN-001",
                "file_type": "svg",
                "file_path": "structure/structure_plan.svg",
                "scale": "1:100",
                "version": "A",
                "level": "1F",
            },
            {
                "drawing_id": "E-PLAN-001",
                "project_id": PROJECT_ID,
                "discipline": "electrical",
                "title": "工业厂房电气平面图",
                "sheet_number": "E-PLAN-001",
                "file_type": "svg",
                "file_path": "electrical/electrical_plan.svg",
                "scale": "1:100",
                "version": "A",
                "level": "1F",
            },
        ],
    }
    (root / "project_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    expected = [
        ["EXP-001", "DEMO-QUALITY-SHEET-NUMBER-001", "建筑图图号缺失", "A-PLAN-001", [700, 490, 840, 525], "high"],
        ["EXP-002", "DEMO-COORD-GRID-001", "建筑与结构轴网编号不一致", "S-PLAN-001", [360, 70, 405, 530], "high"],
        ["EXP-003", "DEMO-COORD-OPENING-001", "建筑洞口未在结构图体现", "A-PLAN-001", [500, 90, 560, 120], "high"],
        ["EXP-004", "DEMO-COORD-COLUMN-DOOR-001", "结构柱与建筑门洞冲突", "S-PLAN-001", [260, 492, 330, 555], "critical"],
        ["EXP-005", "DEMO-COORD-ELEC-DOOR-001", "配电箱位于门开启范围", "E-PLAN-001", [275, 455, 320, 500], "high"],
        ["EXP-006", "DEMO-ELEC-EQUIP-ID-001", "电气设备编号重复", "E-PLAN-001", [420, 210, 540, 255], "medium"],
        ["EXP-007", "DEMO-ELEC-EQUIP-MODEL-001", "电气设备型号缺失", "E-PLAN-001", [420, 210, 455, 245], "medium"],
        ["EXP-008", "DEMO-COORD-ELEVATION-001", "跨专业标高不一致", "S-PLAN-001", [505, 210, 555, 260], "medium"],
    ]
    issues = [
        {
            "expected_id": issue_id,
            "rule_id": rule_id,
            "title": title,
            "drawing_id": drawing_id,
            "bbox": bbox,
            "severity": severity,
            "must_detect": True,
        }
        for issue_id, rule_id, title, drawing_id, bbox, severity in expected
    ]
    (root / "expected_issues.json").write_text(json.dumps(issues, ensure_ascii=False, indent=2), encoding="utf-8")

