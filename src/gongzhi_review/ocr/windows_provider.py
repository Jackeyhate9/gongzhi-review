from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path

from .base import OCRProvider, elapsed_ms
from .schemas import OCRBlock, OCRProviderResult


class WindowsOCRProvider(OCRProvider):
    name = "windows-ocr"
    supports_confidence = False

    def __init__(self, language: str = "zh-Hans-CN") -> None:
        self.language = language

    def is_available(self) -> tuple[bool, str | None]:
        probe = subprocess.run(
            [
                "powershell",
                "-NoProfile",
                "-Command",
                "[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime] | Out-Null; "
                "[Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages.Count",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=10,
        )
        if probe.returncode != 0:
            return False, (probe.stderr or probe.stdout).strip() or "Windows OCR API unavailable"
        return True, None

    def extract(self, path: Path, default_bbox: list[float] | None = None, page: int = 1) -> OCRProviderResult:
        available, reason = self.is_available()
        if not available:
            return self.unavailable_result(reason or "Windows OCR unavailable")
        source_path = path
        scale = 1.0
        rendered_path: Path | None = None
        if path.suffix.lower() == ".pdf":
            try:
                rendered_path, scale = _render_pdf_page(path, page)
                source_path = rendered_path
            except Exception as exc:
                return OCRProviderResult(provider=self.name, available=True, error=f"PDF render failed before Windows OCR: {exc}")
        elif path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff"}:
            return OCRProviderResult(
                provider=self.name,
                available=True,
                warnings=["Windows OCR supports raster images and rendered PDF pages only"],
                supports_bbox=self.supports_bbox,
                supports_confidence=self.supports_confidence,
            )
        start = time.perf_counter()
        script = Path(__file__).resolve().parents[3] / "scripts" / "windows_ocr.ps1"
        try:
            process = subprocess.run(
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), "-Path", str(source_path), "-Language", self.language],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=120,
            )
            if process.returncode != 0:
                raise RuntimeError((process.stderr or process.stdout).strip())
            payload = json.loads(process.stdout)
            blocks = [
                _scale_block(OCRBlock.model_validate({**block, "page": page}), scale, rendered_path)
                for block in payload.get("blocks", [])
                if isinstance(block, dict) and block.get("text")
            ]
            return OCRProviderResult(
                provider=self.name,
                available=True,
                blocks=blocks,
                elapsed_ms=elapsed_ms(start),
                warnings=[] if blocks else ["Windows OCR returned no text"],
                supports_bbox=self.supports_bbox,
                supports_confidence=self.supports_confidence,
            )
        except Exception as exc:
            return OCRProviderResult(
                provider=self.name,
                available=True,
                elapsed_ms=elapsed_ms(start),
                error=str(exc),
                supports_bbox=self.supports_bbox,
                supports_confidence=self.supports_confidence,
            )


def _render_pdf_page(path: Path, page: int) -> tuple[Path, float]:
    import fitz

    scale = 2.0
    output_dir = Path("artifacts") / "ocr_rendered"
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / f"{path.stem}-page-{page}.png"
    with fitz.open(path) as doc:
        page_index = max(0, min(page - 1, doc.page_count - 1))
        pixmap = doc[page_index].get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        pixmap.save(output)
    return output, scale


def _scale_block(block: OCRBlock, scale: float, rendered_path: Path | None) -> OCRBlock:
    if scale == 1.0:
        return block
    bbox = [value / scale for value in block.bbox]
    raw = dict(block.raw_output or {})
    raw["rendered_image"] = str(rendered_path) if rendered_path else None
    raw["render_scale"] = scale
    return block.model_copy(update={"bbox": bbox, "raw_output": raw})
