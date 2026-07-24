from __future__ import annotations

import time
from pathlib import Path

from .base import OCRProvider, elapsed_ms
from .schemas import OCRProviderResult


class VisionOCRProvider(OCRProvider):
    name = "vision"
    supports_bbox = False
    supports_confidence = False

    def is_available(self) -> tuple[bool, str | None]:
        return True, "vision OCR fallback is only used for semantic checks; it does not produce trusted OCR blocks"

    def extract(self, path: Path, default_bbox: list[float] | None = None, page: int = 1) -> OCRProviderResult:
        start = time.perf_counter()
        return OCRProviderResult(
            provider=self.name,
            available=True,
            elapsed_ms=elapsed_ms(start),
            warnings=["vision fallback is not a trusted bbox OCR source"],
            supports_bbox=False,
            supports_confidence=False,
        )
