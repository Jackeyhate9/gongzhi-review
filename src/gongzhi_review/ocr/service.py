from __future__ import annotations

import os
from pathlib import Path

from .paddle_provider import PaddleOCRProvider
from .schemas import OCRBlock, OCRProviderResult
from .settings import load_ocr_settings
from .sidecar_provider import SidecarOCRProvider
from .unlimited_ocr_provider import UnlimitedOCRProvider
from .vision_provider import VisionOCRProvider
from .windows_provider import WindowsOCRProvider


class OCRService:
    def __init__(self, provider_name: str | None = None) -> None:
        self.provider_name = (provider_name or os.getenv("OCR_PROVIDER") or load_ocr_settings().provider).strip().lower()
        self.providers = {
            "sidecar": SidecarOCRProvider(),
            "windows-ocr": WindowsOCRProvider(),
            "paddle": PaddleOCRProvider(),
            "unlimited-ocr": UnlimitedOCRProvider(),
            "vision": VisionOCRProvider(),
        }

    def status(self) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        for name, provider in self.providers.items():
            available, reason = provider.is_available()
            rows.append(
                {
                    "provider": name,
                    "available": available,
                    "reason": reason,
                    "supports_bbox": provider.supports_bbox,
                    "supports_confidence": provider.supports_confidence,
                    "selected": self.provider_name == name or (self.provider_name == "auto" and name == "paddle"),
                }
            )
        return rows

    def extract(self, path: Path, default_bbox: list[float] | None = None, page: int = 1) -> tuple[list[OCRBlock], list[OCRProviderResult]]:
        results: list[OCRProviderResult] = []
        provider_order = self._provider_order()
        blocks: list[OCRBlock] = []
        for name in provider_order:
            provider = self.providers[name]
            result = provider.extract(path, default_bbox, page)
            results.append(result)
            if result.blocks:
                blocks.extend(result.blocks)
                if self.provider_name != "auto":
                    break
        return blocks, results

    def _provider_order(self) -> list[str]:
        if self.provider_name == "auto":
            return ["sidecar", "windows-ocr", "paddle", "unlimited-ocr", "vision"]
        return [self.provider_name] if self.provider_name in self.providers else ["sidecar"]
