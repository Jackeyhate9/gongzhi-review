from __future__ import annotations

import json
from pathlib import Path

from .adapters import build_uploaded_project
from .models import ProjectState


SAMPLE_PROJECT_ID = "sample-real-formats"


def _write_pdf(path: Path) -> None:
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), "E-PLAN-001 electrical plan scale 1:100")
    page.insert_text((72, 104), "Distribution room equipment schedule")
    page.insert_text((72, 136), "DB-1 model PXTR; M-1 motor")
    doc.save(path)
    doc.close()


def _write_png_with_ocr(path: Path) -> None:
    from PIL import Image, ImageDraw

    image = Image.new("RGB", (640, 360), "white")
    draw = ImageDraw.Draw(image)
    draw.rectangle((40, 50, 590, 290), outline=(31, 41, 55), width=3)
    draw.line((80, 50, 80, 290), fill=(148, 163, 184), width=2)
    draw.line((320, 50, 320, 290), fill=(148, 163, 184), width=2)
    draw.text((48, 24), "A-PLAN-001 architecture plan", fill=(15, 23, 42))
    draw.text((420, 312), "scale 1:100", fill=(15, 23, 42))
    image.save(path)
    sidecar = path.with_suffix(".ocr.json")
    sidecar.write_text(
        json.dumps(
            {
                "blocks": [
                    {"text": "A-PLAN-001 architecture plan", "bbox": [45, 20, 260, 42], "confidence": 0.92},
                    {"text": "scale 1:100", "bbox": [420, 310, 525, 334], "confidence": 0.88},
                ]
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def _write_dxf(path: Path) -> None:
    import ezdxf

    doc = ezdxf.new()
    msp = doc.modelspace()
    msp.add_line((0, 0), (1000, 0), dxfattribs={"layer": "GRID"})
    msp.add_line((0, 400), (1000, 400), dxfattribs={"layer": "GRID"})
    msp.add_circle((260, 120), 35, dxfattribs={"layer": "COLUMN"})
    msp.add_text("S-PLAN-001 structure plan", dxfattribs={"layer": "TEXT"}).set_placement((10, 10))
    msp.add_text("scale 1:100", dxfattribs={"layer": "TEXT"}).set_placement((10, 55))
    doc.saveas(path)


def build_real_format_sample(root: Path) -> list[Path]:
    root.mkdir(parents=True, exist_ok=True)
    pdf = root / "electrical_real_sample.pdf"
    png = root / "architecture_real_sample.png"
    dxf = root / "structure_real_sample.dxf"
    _write_pdf(pdf)
    _write_png_with_ocr(png)
    _write_dxf(dxf)
    return [pdf, png, dxf]


def build_real_format_sample_project(root: Path) -> ProjectState:
    files = build_real_format_sample(root)
    return build_uploaded_project(SAMPLE_PROJECT_ID, "真实 PDF/PNG/DXF 样例项目", files)
