from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Callable

from .geometry import bbox_distance, bbox_expand, bbox_intersects
from .models import Drawing, EngineeringObject, Evidence, Issue, IssueLocation, ProjectState, RuleDefinition


DISCLAIMER = "演示规则，非正式规范条文；AI 检测结果仅供人工审图辅助。"


def load_rules(root: Path) -> list[RuleDefinition]:
    rules: list[RuleDefinition] = []
    for path in sorted(root.rglob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, list):
            rules.extend(RuleDefinition.model_validate(item) for item in data)
        else:
            rules.append(RuleDefinition.model_validate(data))
    return [rule for rule in rules if rule.enabled]


def _issue(
    rule: RuleDefinition,
    title: str,
    description: str,
    drawings: list[Drawing],
    objects: list[EngineeringObject],
    bbox: list[float],
    detected: dict,
    required: dict,
    confidence: float = 0.95,
) -> Issue:
    drawing_refs = list(dict.fromkeys([d.drawing_id for d in drawings] + [o.drawing_id for o in objects]))
    object_refs = [o.object_id for o in objects]
    evidence = [
        Evidence(
            evidence_id=f"EV-{rule.rule_id}-{len(object_refs)}",
            drawing_id=drawing_refs[0] if drawing_refs else "unknown",
            object_ids=object_refs,
            bbox=bbox,
            note=rule.disclaimer,
            file=drawings[0].file_path if drawings else (objects[0].source.file if objects else ""),
        )
    ]
    return Issue(
        issue_id=f"ISS-{rule.rule_id}-{abs(hash((title, tuple(bbox)))) % 100000}",
        rule_id=rule.rule_id,
        category=rule.category,
        disciplines=rule.disciplines,
        severity=rule.severity,
        title=title,
        description=description,
        drawing_refs=drawing_refs,
        object_refs=object_refs,
        location=IssueLocation(level=objects[0].level if objects else None, bbox=bbox),
        detected_values=detected,
        required_values=required,
        evidence=evidence,
        confidence=confidence,
        generated_by="rule_engine",
    )


def _by_type(state: ProjectState, discipline: str, object_type: str) -> list[EngineeringObject]:
    return [o for o in state.objects if o.discipline == discipline and o.object_type == object_type]


def _drawing(state: ProjectState, discipline: str) -> Drawing | None:
    return next((d for d in state.drawings if d.discipline == discipline), None)


def _quality_required_metadata(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    field = rule.parameters["field"]
    label = rule.parameters["label"]
    issues = []
    for drawing in state.drawings:
        if not getattr(drawing, field):
            issues.append(_issue(rule, f"{drawing.title or drawing.drawing_id}{label}缺失", f"图纸元数据字段 `{field}` 未填写。", [drawing], [], [700, 490, 840, 525], {field: None}, {field: "required"}))
    return issues


def _discipline_known(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    return [
        _issue(rule, "专业识别失败", "图纸专业未能归类到建筑、结构或电气。", [d], [], [0, 0, 100, 100], {"discipline": d.discipline}, {"discipline": "architecture|structure|electrical"})
        for d in state.drawings
        if d.discipline == "unknown"
    ]


def _duplicate_sheet(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    counts = Counter(d.sheet_number for d in state.drawings if d.sheet_number)
    issues = []
    for number, count in counts.items():
        if count > 1:
            drawings = [d for d in state.drawings if d.sheet_number == number]
            issues.append(_issue(rule, f"图纸编号重复：{number}", "多个图纸使用同一图号。", drawings, [], [700, 490, 840, 525], {"count": count}, {"unique": True}))
    return issues


def _grid_labels_match(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    arch = {o.label for o in _by_type(state, "architecture", "grid")}
    struct = {o.label for o in _by_type(state, "structure", "grid")}
    if arch == struct:
        return []
    sd = _drawing(state, "structure")
    obj = next((o for o in _by_type(state, "structure", "grid") if o.label not in arch), None)
    return [_issue(rule, "建筑与结构轴网编号不一致", "结构轴网编号未能与建筑轴网集合一致。", [d for d in [sd] if d], [obj] if obj else [], obj.bbox if obj else [360, 70, 405, 530], {"architecture": sorted(arch), "structure": sorted(struct)}, {"labels_match": True})]


def _opening_match(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    tolerance = float(rule.parameters.get("position_tolerance", 30))
    struct = _by_type(state, "structure", "opening")
    issues = []
    for opening in _by_type(state, "architecture", "opening"):
        if not any(bbox_distance(opening.bbox, s.bbox) <= tolerance for s in struct):
            drawing = _drawing(state, "architecture")
            issues.append(_issue(rule, "建筑洞口未在结构图体现", f"建筑洞口 {opening.label} 未匹配到结构洞口。", [d for d in [drawing] if d], [opening], opening.bbox, {"opening": opening.label}, {"structure_opening_within": tolerance}))
    return issues


def _column_door_conflict(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    issues = []
    doors = _by_type(state, "architecture", "door")
    for column in _by_type(state, "structure", "column"):
        for door in doors:
            if bbox_intersects(column.bbox, bbox_expand(door.bbox, 0)):
                drawing = _drawing(state, "structure")
                issues.append(_issue(rule, "结构柱与建筑门洞冲突", f"结构柱 {column.label} 与建筑门洞 {door.label} 平面范围重叠。", [d for d in [drawing] if d], [column, door], column.bbox, {"column": column.label, "door": door.label}, {"intersection": False}, 0.98))
    return issues


def _equipment_door_swing(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    issues = []
    doors = _by_type(state, "architecture", "door")
    for equipment in _by_type(state, "electrical", "equipment"):
        for door in doors:
            swing = door.properties.get("swing_bbox")
            if swing and bbox_intersects(equipment.bbox, swing):
                drawing = _drawing(state, "electrical")
                issues.append(_issue(rule, "配电箱位于门开启范围", f"设备 {equipment.label} 与门 {door.label} 开启范围冲突。", [d for d in [drawing] if d], [equipment, door], equipment.bbox, {"equipment": equipment.label}, {"outside_door_swing": True}))
    return issues


def _equipment_duplicate_id(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    equipment = _by_type(state, "electrical", "equipment")
    counts = Counter(o.label for o in equipment if o.label)
    issues = []
    for label, count in counts.items():
        if count > 1:
            objs = [o for o in equipment if o.label == label]
            bbox = [min(o.bbox[0] for o in objs), min(o.bbox[1] for o in objs), max(o.bbox[2] for o in objs), max(o.bbox[3] for o in objs)]
            drawing = _drawing(state, "electrical")
            issues.append(_issue(rule, "电气设备编号重复", f"电气设备编号 {label} 出现 {count} 次。", [d for d in [drawing] if d], objs, bbox, {"label": label, "count": count}, {"unique": True}))
    return issues


def _equipment_required_property(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    prop = rule.parameters["property"]
    label = rule.parameters["label"]
    issues = []
    for equipment in _by_type(state, "electrical", "equipment"):
        if not equipment.properties.get(prop):
            drawing = _drawing(state, "electrical")
            issues.append(_issue(rule, f"电气设备{label}缺失", f"电气设备 {equipment.label} 缺少 {label}。", [d for d in [drawing] if d], [equipment], equipment.bbox, {prop: equipment.properties.get(prop)}, {prop: "required"}))
    return issues


def _elevation_mismatch(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    issues = []
    for obj in state.objects:
        if obj.elevation and abs(obj.elevation) > float(rule.parameters.get("tolerance", 0.05)):
            drawing = next((d for d in state.drawings if d.drawing_id == obj.drawing_id), None)
            issues.append(_issue(rule, "跨专业标高不一致", f"{obj.label} 标高 {obj.elevation} 与 1F 基准不一致。", [d for d in [drawing] if d], [obj], obj.bbox, {"elevation": obj.elevation}, {"elevation": 0.0}))
    return issues


def _electrical_structural_conflict(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    issues = []
    columns = _by_type(state, "structure", "column")
    for equipment in _by_type(state, "electrical", "equipment") + _by_type(state, "electrical", "opening"):
        for column in columns:
            if bbox_intersects(equipment.bbox, column.bbox):
                drawing = _drawing(state, "electrical")
                issues.append(_issue(rule, "电气对象与结构构件冲突", f"电气对象 {equipment.label} 与结构柱 {column.label} 冲突。", [d for d in [drawing] if d], [equipment, column], equipment.bbox, {"electrical": equipment.label, "structure": column.label}, {"intersection": False}))
    return issues


def _door_min_width(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    min_width = float(rule.parameters.get("min_width", 800))
    issues = []
    for door in _by_type(state, "architecture", "door"):
        width = float(door.properties.get("width", 0))
        if width < min_width:
            drawing = _drawing(state, "architecture")
            issues.append(_issue(rule, "门洞宽度低于演示阈值", f"门洞 {door.label} 宽度 {width} 小于演示阈值。", [d for d in [drawing] if d], [door], door.bbox, {"width": width}, {"min_width": min_width}))
    return issues


def _material_required(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    issues = []
    for obj in [o for o in state.objects if o.object_type in {"wall", "column"}]:
        if not obj.properties.get("material"):
            drawing = next((d for d in state.drawings if d.drawing_id == obj.drawing_id), None)
            issues.append(_issue(rule, "材料字段缺失", f"{obj.object_type} {obj.label} 缺少材料字段。", [d for d in [drawing] if d], [obj], obj.bbox, {"material": None}, {"material": "required"}))
    return issues


def _low_confidence_manual_review(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    threshold = float(rule.parameters.get("threshold", 0.7))
    issues = []
    for obj in state.objects:
        if obj.source.confidence < threshold:
            drawing = next((d for d in state.drawings if d.drawing_id == obj.drawing_id), None)
            issues.append(_issue(rule, "低置信度对象需人工复核", f"{obj.label or obj.object_id} 解析置信度不足。", [d for d in [drawing] if d], [obj], obj.bbox, {"confidence": obj.source.confidence}, {"min_confidence": threshold}, obj.source.confidence))
    return issues


def _ifc_basic_quality(state: ProjectState, rule: RuleDefinition) -> list[Issue]:
    ifc_drawings = [drawing for drawing in state.drawings if drawing.file_type == "ifc"]
    issues = []
    check_label = rule.parameters.get("check_label", "IFC 基础数据质量检查")
    required = rule.parameters.get("required", "IfcOpenShell adapter")
    for drawing in ifc_drawings:
        objects = [obj for obj in state.objects if obj.drawing_id == drawing.drawing_id]
        bbox = objects[0].bbox if objects else [20, 20, 380, 80]
        issues.append(
            _issue(
                rule,
                str(check_label),
                f"{drawing.title or drawing.drawing_id} 已识别为 IFC，{check_label} 需要在正式适配器中复核。",
                [drawing],
                objects[:1],
                bbox,
                {"file_type": drawing.file_type, "adapter": objects[0].source.parser if objects else "ifc_adapter"},
                {"required": required},
                0.75,
            )
        )
    return issues


CHECKS: dict[str, Callable[[ProjectState, RuleDefinition], list[Issue]]] = {
    "quality_required_metadata": _quality_required_metadata,
    "discipline_known": _discipline_known,
    "duplicate_sheet": _duplicate_sheet,
    "grid_labels_match": _grid_labels_match,
    "opening_match": _opening_match,
    "column_door_conflict": _column_door_conflict,
    "equipment_door_swing": _equipment_door_swing,
    "equipment_duplicate_id": _equipment_duplicate_id,
    "equipment_required_property": _equipment_required_property,
    "elevation_mismatch": _elevation_mismatch,
    "electrical_structural_conflict": _electrical_structural_conflict,
    "door_min_width": _door_min_width,
    "material_required": _material_required,
    "low_confidence_manual_review": _low_confidence_manual_review,
    "ifc_basic_quality": _ifc_basic_quality,
}


def run_rules(state: ProjectState, rules: list[RuleDefinition]) -> list[Issue]:
    issues: list[Issue] = []
    seen: set[tuple[str, tuple[float, ...], str]] = set()
    for rule in rules:
        check = CHECKS.get(rule.check_type)
        if not check:
            continue
        for issue in check(state, rule):
            key = (issue.rule_id, tuple(issue.location.bbox), issue.title)
            if key not in seen and issue.evidence:
                seen.add(key)
                issues.append(issue)
    return issues
