from __future__ import annotations

import html
import re
from pathlib import Path

from .llm import get_ai_service
from .models import ProjectState
from .ai.providers import MockProvider


SVG_OPEN_RE = re.compile(r"<svg\b[^>]*>", re.IGNORECASE)
SVG_CLOSE_RE = re.compile(r"</svg>\s*$", re.IGNORECASE)


def _safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "-", value).strip("-")[:120] or "evidence"


def _svg_inner(path: Path) -> str:
    text = path.read_text(encoding="utf-8", errors="ignore")
    text = SVG_OPEN_RE.sub("", text, count=1)
    return SVG_CLOSE_RE.sub("", text)


def _fallback_drawing(title: str, bbox: list[float]) -> str:
    x1, y1, x2, y2 = bbox if len(bbox) >= 4 else [80, 80, 240, 160]
    width = max(900, x2 + 80)
    height = max(620, y2 + 80)
    return (
        f'<rect width="{width}" height="{height}" fill="#f8fafc"/>'
        f'<text x="36" y="44" font-size="22" font-family="Arial" fill="#172033">{html.escape(title)}</text>'
        f'<rect x="{x1}" y="{y1}" width="{max(x2 - x1, 1)}" height="{max(y2 - y1, 1)}" fill="#fee2e2" stroke="#dc2626" stroke-width="3"/>'
    )


def _annotated_svg(title: str, rule_id: str, source_file: str, bbox: list[float]) -> str:
    source = Path(source_file)
    if source.suffix.lower() == ".svg" and source.exists():
        content = _svg_inner(source)
        view_box = "0 0 900 620"
    else:
        content = _fallback_drawing(title, bbox)
        view_box = "0 0 900 620"

    x1, y1, x2, y2 = bbox if len(bbox) >= 4 else [80, 80, 240, 160]
    x = min(x1, x2)
    y = min(y1, y2)
    width = max(abs(x2 - x1), 1)
    height = max(abs(y2 - y1), 1)
    label_x = min(x, 610)
    label_y = max(24, y - 12)
    label = html.escape(f"{rule_id} | {title}")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="900" height="620" viewBox="{view_box}">
{content}
<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="rgba(220,38,38,0.12)" stroke="#dc2626" stroke-width="4"/>
<path d="M {x} {y} h 42 M {x} {y} v 42 M {x + width} {y + height} h -42 M {x + width} {y + height} v -42" fill="none" stroke="#7f1d1d" stroke-width="2"/>
<rect x="{label_x}" y="{label_y - 22}" width="282" height="22" rx="3" fill="#7f1d1d" opacity="0.94"/>
<text x="{label_x + 8}" y="{label_y - 7}" font-size="12" font-family="Arial, Microsoft YaHei, sans-serif" font-weight="700" fill="#fff">{label}</text>
</svg>"""


def _bbox_with_margin(bbox: list[float], margin: float = 48) -> tuple[float, float, float, float]:
    x1, y1, x2, y2 = bbox if len(bbox) >= 4 else [80, 80, 240, 160]
    x = min(x1, x2)
    y = min(y1, y2)
    width = max(abs(x2 - x1), 1)
    height = max(abs(y2 - y1), 1)
    return max(0, x - margin), max(0, y - margin), width + margin * 2, height + margin * 2


def _slice_svg(title: str, rule_id: str, source_file: str, bbox: list[float]) -> str:
    source = Path(source_file)
    content = _svg_inner(source) if source.suffix.lower() == ".svg" and source.exists() else _fallback_drawing(title, bbox)
    view_x, view_y, view_w, view_h = _bbox_with_margin(bbox)
    x1, y1, x2, y2 = bbox if len(bbox) >= 4 else [80, 80, 240, 160]
    x = min(x1, x2)
    y = min(y1, y2)
    width = max(abs(x2 - x1), 1)
    height = max(abs(y2 - y1), 1)
    label = html.escape(f"{rule_id} | region slice")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="720" height="520" viewBox="{view_x} {view_y} {view_w} {view_h}">
{content}
<rect x="{x}" y="{y}" width="{width}" height="{height}" fill="rgba(220,38,38,0.16)" stroke="#dc2626" stroke-width="4"/>
<text x="{view_x + 10}" y="{view_y + 24}" font-size="14" font-family="Arial, Microsoft YaHei, sans-serif" font-weight="700" fill="#7f1d1d">{label}</text>
</svg>"""


def _write_raster_slice(source_file: str, bbox: list[float], path: Path) -> bool:
    source = Path(source_file)
    if source.suffix.lower() not in {".png", ".jpg", ".jpeg"} or not source.exists():
        return False
    try:
        from PIL import Image

        with Image.open(source) as image:
            view_x, view_y, view_w, view_h = _bbox_with_margin(bbox)
            box = (
                max(0, int(view_x)),
                max(0, int(view_y)),
                min(image.width, int(view_x + view_w)),
                min(image.height, int(view_y + view_h)),
            )
            if box[2] <= box[0] or box[3] <= box[1]:
                return False
            image.crop(box).save(path)
        return True
    except Exception:
        return False


def _write_pdf_slice(source_file: str, bbox: list[float], path: Path) -> bool:
    source = Path(source_file)
    if source.suffix.lower() != ".pdf" or not source.exists():
        return False
    try:
        import fitz

        view_x, view_y, view_w, view_h = _bbox_with_margin(bbox)
        with fitz.open(source) as doc:
            if not doc.page_count:
                return False
            page = doc[0]
            clip = fitz.Rect(view_x, view_y, view_x + view_w, view_y + view_h) & page.rect
            if clip.is_empty:
                return False
            pixmap = page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=clip, alpha=False)
            pixmap.save(path)
        return True
    except Exception:
        return False


def _write_region_slice(title: str, rule_id: str, source_file: str, bbox: list[float], path: Path) -> None:
    raster_path = path.with_suffix(".png")
    if _write_raster_slice(source_file, bbox, raster_path) or _write_pdf_slice(source_file, bbox, raster_path):
        if path.exists():
            path.unlink()
        return
    path.write_text(_slice_svg(title, rule_id, source_file, bbox), encoding="utf-8")


def _relative_artifact(path: Path) -> str:
    try:
        return path.relative_to(Path.cwd()).as_posix()
    except ValueError:
        return str(path.resolve().as_posix())


def attach_evidence_artifacts(project: ProjectState, output_dir: Path, ai_issue_limit: int | None = None) -> None:
    evidence_dir = output_dir / "evidence" / _safe_name(project.project_id)
    slice_dir = output_dir / "evidence_slices" / _safe_name(project.project_id)
    evidence_dir.mkdir(parents=True, exist_ok=True)
    slice_dir.mkdir(parents=True, exist_ok=True)
    for folder in [evidence_dir, slice_dir]:
        for stale_file in list(folder.glob("*.svg")) + list(folder.glob("*.png")):
            try:
                stale_file.unlink()
            except OSError:
                pass
    drawing_by_id = {drawing.drawing_id: drawing for drawing in project.drawings}
    ai = get_ai_service()
    fallback = MockProvider()
    for issue_index, issue in enumerate(project.issues):
        model_enabled = ai_issue_limit is None or issue_index < ai_issue_limit
        issue.ai_explanation = (
            ai.explain_issue(issue.title, issue.severity) if model_enabled else fallback.explain_issue(issue.title, issue.severity)
        ).model_dump()
        for index, evidence in enumerate(issue.evidence):
            drawing = drawing_by_id.get(evidence.drawing_id)
            source_file = drawing.file_path if drawing else evidence.file
            filename = f"{_safe_name(issue.issue_id)}-{index + 1}.svg"
            path = evidence_dir / filename
            path.write_text(_annotated_svg(issue.title, issue.rule_id, source_file, evidence.bbox), encoding="utf-8")
            slice_path = slice_dir / f"{_safe_name(issue.issue_id)}-{index + 1}.svg"
            _write_region_slice(issue.title, issue.rule_id, source_file, evidence.bbox, slice_path)
            effective_slice = slice_path.with_suffix(".png") if slice_path.with_suffix(".png").exists() else slice_path
            evidence.file = _relative_artifact(path)
            evidence.region_file = _relative_artifact(effective_slice)
            evidence.ai_verification = (
                ai.verify_region(issue.title, evidence.region_file, evidence.bbox)
                if model_enabled
                else fallback.verify_region(issue.title, evidence.region_file, evidence.bbox)
            ).model_dump()
