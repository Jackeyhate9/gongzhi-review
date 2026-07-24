from __future__ import annotations

from pathlib import Path
from uuid import uuid4

from .models import Drawing, EngineeringObject, ProjectState
from .ocr import OCRService
from .parser import parse_demo_svg
from .llm import get_ai_service


ALLOWED_FILE_TYPES = {"pdf", "png", "jpg", "jpeg", "svg", "dxf", "ifc", "dwg"}
RASTER_TYPES = {"png", "jpg", "jpeg"}


def identify_file_type(path: Path) -> str:
    suffix = path.suffix.lower().lstrip(".")
    if suffix not in ALLOWED_FILE_TYPES:
        raise ValueError(f"Unsupported drawing file type: {suffix or 'unknown'}")
    return suffix


def infer_discipline(filename: str, override: str | None = None) -> str:
    if override in {"architecture", "structure", "electrical", "unknown"}:
        return override
    name = filename.lower()
    if any(token in name for token in ["architecture", "architectural", "arch", "建筑", "建施", "a-"]):
        return "architecture"
    if any(token in name for token in ["structure", "structural", "struct", "结构", "结施", "s-"]):
        return "structure"
    if any(token in name for token in ["electrical", "electric", "elec", "电气", "电施", "e-"]):
        return "electrical"
    return "unknown"


def make_drawing(project_id: str, path: Path, discipline: str | None = None) -> Drawing:
    file_type = identify_file_type(path)
    inferred = infer_discipline(path.name, discipline)
    stem = path.stem
    sheet_number = stem.upper() if file_type != "dwg" else None
    return Drawing(
        drawing_id=f"{inferred[:1].upper() if inferred != 'unknown' else 'U'}-{stem}-{uuid4().hex[:6]}",
        project_id=project_id,
        discipline=inferred,  # type: ignore[arg-type]
        title=f"{stem} 上传图纸",
        sheet_number=sheet_number,
        file_type=file_type,
        file_path=str(path.as_posix()),
        scale=None,
        version=None,
        level="1F",
    )


def _object(
    project_id: str,
    drawing: Drawing,
    object_type: str,
    label: str | None,
    bbox: list[float],
    parser: str,
    confidence: float,
    *,
    layer: str | None = None,
    page: int = 1,
    properties: dict | None = None,
) -> EngineeringObject:
    return EngineeringObject.model_validate(
        {
            "object_id": f"{drawing.drawing_id}-{object_type}-{uuid4().hex[:8]}",
            "project_id": project_id,
            "drawing_id": drawing.drawing_id,
            "discipline": drawing.discipline,
            "object_type": object_type,
            "label": label,
            "geometry": {"type": "bbox", "coordinates": bbox},
            "bbox": bbox,
            "level": drawing.level,
            "elevation": 0,
            "dimensions": {},
            "properties": properties or {},
            "source": {"file": drawing.file_path, "page": page, "layer": layer, "parser": parser, "confidence": confidence},
        }
    )


def _placeholder_object(project_id: str, drawing: Drawing, parser: str, confidence: float, note: str) -> EngineeringObject:
    return _object(
        project_id,
        drawing,
        "text",
        note,
        [20, 20, 380, 80],
        parser,
        confidence,
        properties={"adapter_status": note},
    )


def _ocr_objects(project_id: str, drawing: Drawing, path: Path, default_bbox: list[float]) -> list[EngineeringObject]:
    objects: list[EngineeringObject] = []
    blocks, results = OCRService().extract(path, default_bbox)
    for block in blocks:
        parser_name = block.source if block.source.endswith("_ocr") else f"{block.source}_ocr"
        objects.append(
            _object(
                project_id,
                drawing,
                "text",
                block.text[:80],
                block.bbox,
                parser_name,
                block.confidence if block.confidence is not None else 0.5,
                page=block.page,
                properties={"text": block.text, "ocr_source": block.source, "raw_ocr": block.raw_output},
            )
        )
    if not objects:
        errors = [
            {"provider": result.provider, "available": result.available, "error": result.error, "warnings": result.warnings}
            for result in results
        ]
        if errors:
            objects.append(
                _object(
                    project_id,
                    drawing,
                    "text",
                    "OCR 未获得可用文本块",
                    default_bbox,
                    "ocr_service_status",
                    0.35,
                    properties={"requires_ocr": True, "ocr_attempts": errors},
                )
            )
    return objects


def _parse_pdf(project_id: str, drawing: Drawing, path: Path) -> list[EngineeringObject]:
    try:
        import fitz
    except Exception as exc:
        return [_placeholder_object(project_id, drawing, "pdf_adapter", 0.45, f"PDF 解析依赖不可用：{exc}")]

    objects: list[EngineeringObject] = []
    first_page_bbox = [0, 0, 600, 800]
    try:
        with fitz.open(path) as doc:
            if doc.page_count:
                rect = doc[0].rect
                first_page_bbox = [float(rect.x0), float(rect.y0), float(rect.x1), float(rect.y1)]
            for page_index, page in enumerate(doc, start=1):
                for block_index, block in enumerate(page.get_text("blocks"), start=1):
                    x0, y0, x1, y1, text, *_ = block
                    clean = str(text).strip()
                    if not clean:
                        continue
                    objects.append(
                        _object(
                            project_id,
                            drawing,
                            "text",
                            clean[:80],
                            [float(x0), float(y0), float(x1), float(y1)],
                            "pymupdf_text",
                            0.82,
                            page=page_index,
                            properties={"text": clean, "block_index": block_index, "ocr_source": "pdf_native"},
                        )
                    )
    except Exception as exc:
        return [_placeholder_object(project_id, drawing, "pdf_adapter", 0.45, f"PDF 解析失败，已转人工复核：{exc}")]

    objects.extend(_ocr_objects(project_id, drawing, path, first_page_bbox))
    if not objects:
        return [_placeholder_object(project_id, drawing, "pdf_adapter", 0.55, "PDF 未提取到文本对象，需 OCR 或人工复核")]
    return objects


def _parse_image(project_id: str, drawing: Drawing, path: Path) -> list[EngineeringObject]:
    try:
        from PIL import Image
    except Exception as exc:
        return [_placeholder_object(project_id, drawing, "image_adapter", 0.45, f"图片解析依赖不可用：{exc}")]
    try:
        with Image.open(path) as image:
            width, height = image.size
            mode = image.mode
    except Exception as exc:
        return [_placeholder_object(project_id, drawing, "image_adapter", 0.45, f"图片读取失败，已转人工复核：{exc}")]

    default_bbox = [0, 0, float(width), float(height)]
    objects = [
        _object(
            project_id,
            drawing,
            "text",
            f"图像页面 {width}x{height}",
            default_bbox,
            "pillow_image_metadata",
            0.65,
            properties={"width": width, "height": height, "mode": mode, "requires_ocr": True, "ocr_source": "manual"},
        )
    ]
    objects.extend(_ocr_objects(project_id, drawing, path, default_bbox))
    return objects


def _classify_dxf_entity(entity_type: str, layer: str) -> str:
    name = f"{entity_type} {layer}".lower()
    if "grid" in name or "axis" in name or "轴" in name:
        return "grid"
    if "door" in name or "门" in name:
        return "door"
    if "opening" in name or "hole" in name or "洞" in name:
        return "opening"
    if "equip" in name or "device" in name or "电" in name:
        return "equipment"
    if "column" in name or "col" in name or "柱" in name:
        return "column"
    if entity_type in {"TEXT", "MTEXT"}:
        return "text"
    return "wall"


def _dxf_bbox(points: list[tuple[float, float]]) -> list[float]:
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return [min(xs), min(ys), max(xs), max(ys)]


def _parse_dxf(project_id: str, drawing: Drawing, path: Path) -> list[EngineeringObject]:
    try:
        import ezdxf
    except Exception as exc:
        return [_placeholder_object(project_id, drawing, "dxf_adapter", 0.45, f"DXF 解析依赖不可用：{exc}")]

    objects: list[EngineeringObject] = []
    try:
        doc = ezdxf.readfile(path)
        modelspace = doc.modelspace()
        for index, entity in enumerate(modelspace, start=1):
            entity_type = entity.dxftype()
            layer = getattr(entity.dxf, "layer", None)
            object_type = _classify_dxf_entity(entity_type, layer or "")
            label: str | None = None
            bbox: list[float] | None = None
            properties = {"entity_type": entity_type}
            if entity_type == "LINE":
                start = entity.dxf.start
                end = entity.dxf.end
                bbox = _dxf_bbox([(float(start.x), float(start.y)), (float(end.x), float(end.y))])
            elif entity_type in {"LWPOLYLINE", "POLYLINE"}:
                points = [(float(point[0]), float(point[1])) for point in entity.get_points()]
                if points:
                    bbox = _dxf_bbox(points)
                    properties["point_count"] = len(points)
            elif entity_type == "CIRCLE":
                center = entity.dxf.center
                radius = float(entity.dxf.radius)
                bbox = [float(center.x - radius), float(center.y - radius), float(center.x + radius), float(center.y + radius)]
                object_type = "column"
            elif entity_type == "INSERT":
                insert = entity.dxf.insert
                name = entity.dxf.name
                label = str(name)
                object_type = _classify_dxf_entity(name, layer or "")
                bbox = [float(insert.x - 50), float(insert.y - 50), float(insert.x + 50), float(insert.y + 50)]
                properties["block_name"] = name
            elif entity_type == "TEXT":
                insert = entity.dxf.insert
                label = str(entity.dxf.text)
                bbox = [float(insert.x), float(insert.y), float(insert.x + max(len(label), 1) * 60), float(insert.y + 180)]
                properties["text"] = label
                properties["ocr_source"] = "dxf_text"
            elif entity_type == "MTEXT":
                insert = entity.dxf.insert
                label = entity.plain_text()
                bbox = [float(insert.x), float(insert.y), float(insert.x + max(len(label), 1) * 60), float(insert.y + 180)]
                properties["text"] = label
                properties["ocr_source"] = "dxf_text"
            if bbox is None:
                continue
            objects.append(
                _object(
                    project_id,
                    drawing,
                    object_type,
                    label or f"{entity_type}-{index}",
                    bbox,
                    "ezdxf_modelspace",
                    0.78,
                    layer=layer,
                    properties=properties,
                )
            )
    except Exception as exc:
        return [_placeholder_object(project_id, drawing, "dxf_adapter", 0.45, f"DXF 解析失败，已转人工复核：{exc}")]
    if not objects:
        return [_placeholder_object(project_id, drawing, "dxf_adapter", 0.55, "DXF 未提取到可识别实体，需检查图层标准或人工复核")]
    return objects


def extract_objects_for_drawing(project_id: str, drawing: Drawing) -> list[EngineeringObject]:
    path = Path(drawing.file_path)
    if drawing.file_type == "svg":
        objects = parse_demo_svg(path)
        if objects:
            return objects
        return [_placeholder_object(project_id, drawing, "svg_adapter", 0.6, "SVG 未包含工智审图结构化元数据，已转人工复核")]
    if drawing.file_type in RASTER_TYPES:
        return _parse_image(project_id, drawing, path)
    if drawing.file_type == "pdf":
        return _parse_pdf(project_id, drawing, path)
    if drawing.file_type == "dxf":
        return _parse_dxf(project_id, drawing, path)
    if drawing.file_type == "ifc":
        return [_placeholder_object(project_id, drawing, "ifc_adapter", 0.5, "IFC 文件已识别，基础模型统计待接入 IfcOpenShell")]
    if drawing.file_type == "dwg":
        return [_placeholder_object(project_id, drawing, "dwg_detector", 0.4, "DWG 已识别但不阻塞 MVP，请转换为 DXF/PDF 后审查")]
    return []


def _text_for_drawing(drawing: Drawing, objects: list[EngineeringObject]) -> str:
    chunks: list[str] = []
    for obj in objects:
        if obj.drawing_id != drawing.drawing_id:
            continue
        text = obj.properties.get("text") if isinstance(obj.properties, dict) else None
        if text:
            chunks.append(str(text))
        elif obj.label:
            chunks.append(str(obj.label))
    return "\n".join(chunks)[:6000]


def _enrich_drawing_metadata(drawing: Drawing, objects: list[EngineeringObject], *, explicit_discipline: bool) -> None:
    ai = get_ai_service()
    extracted_text = _text_for_drawing(drawing, objects)
    classification = ai.classify_discipline(Path(drawing.file_path).name, extracted_text)
    drawing.ai_classification = classification.model_dump()
    if not explicit_discipline and classification.discipline != "unknown" and classification.confidence >= 0.5:
        drawing.discipline = classification.discipline
        for obj in objects:
            if obj.drawing_id == drawing.drawing_id:
                obj.discipline = classification.discipline

    title_block = ai.extract_title_block(Path(drawing.file_path).name, extracted_text)
    drawing.title_block = title_block.model_dump()
    if title_block.sheet_number:
        drawing.sheet_number = title_block.sheet_number
    if title_block.title and (not drawing.title or drawing.title.startswith(Path(drawing.file_path).stem)):
        drawing.title = title_block.title
    if title_block.scale:
        drawing.scale = title_block.scale
    if title_block.version:
        drawing.version = title_block.version


def build_uploaded_project(project_id: str, name: str, files: list[Path], discipline: str | None = None) -> ProjectState:
    drawings = [make_drawing(project_id, path, discipline) for path in files]
    objects: list[EngineeringObject] = []
    explicit_discipline = discipline in {"architecture", "structure", "electrical"}
    for drawing in drawings:
        drawing_objects = extract_objects_for_drawing(project_id, drawing)
        _enrich_drawing_metadata(drawing, drawing_objects, explicit_discipline=explicit_discipline)
        objects.extend(drawing_objects)
    return ProjectState(project_id=project_id, name=name, drawings=drawings, objects=objects)
