from __future__ import annotations

import importlib.util
import time
from pathlib import Path

from .base import OCRProvider, elapsed_ms
from .schemas import OCRBlock, OCRProviderResult


class PaddleOCRProvider(OCRProvider):
    name = "paddle"

    def is_available(self) -> tuple[bool, str | None]:
        if importlib.util.find_spec("paddleocr") is None:
            return False, "paddleocr is not installed; install optional OCR dependencies first"
        return True, None

    def extract(self, path: Path, default_bbox: list[float] | None = None, page: int = 1) -> OCRProviderResult:
        available, reason = self.is_available()
        if not available:
            return self.unavailable_result(reason or "paddleocr unavailable")
        start = time.perf_counter()
        try:
            from paddleocr import PaddleOCR  # type: ignore

            engine = PaddleOCR(use_angle_cls=True, lang="ch", show_log=False)
            raw_result = engine.ocr(str(path), cls=True)
            blocks = _parse_paddle_result(raw_result, page)
            return OCRProviderResult(
                provider=self.name,
                available=True,
                blocks=blocks,
                elapsed_ms=elapsed_ms(start),
                warnings=[] if blocks else ["paddleocr returned no text blocks"],
            )
        except Exception as exc:
            return OCRProviderResult(provider=self.name, available=True, elapsed_ms=elapsed_ms(start), error=str(exc))


def _bbox_from_points(points: list) -> list[float]:
    xs = [float(point[0]) for point in points]
    ys = [float(point[1]) for point in points]
    return [min(xs), min(ys), max(xs), max(ys)]


def _parse_paddle_result(raw_result: object, page: int) -> list[OCRBlock]:
    blocks: list[OCRBlock] = []
    pages = raw_result if isinstance(raw_result, list) else []
    for page_result in pages:
        rows = page_result if isinstance(page_result, list) else []
        for row in rows:
            if not isinstance(row, (list, tuple)) or len(row) < 2:
                continue
            points, text_info = row[0], row[1]
            if not isinstance(text_info, (list, tuple)) or not text_info:
                continue
            text = str(text_info[0]).strip()
            if not text:
                continue
            confidence = float(text_info[1]) if len(text_info) > 1 and text_info[1] is not None else None
            blocks.append(
                OCRBlock(
                    text=text,
                    bbox=_bbox_from_points(points),
                    confidence=confidence,
                    page=page,
                    source="paddle",
                    raw_output={"points": points, "text_info": list(text_info)},
                )
            )
    return blocks
