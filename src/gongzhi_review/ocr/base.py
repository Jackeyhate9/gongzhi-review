from __future__ import annotations

import time
from abc import ABC, abstractmethod
from pathlib import Path

from .schemas import OCRProviderResult


class OCRProvider(ABC):
    name: str
    supports_bbox = True
    supports_confidence = True

    @abstractmethod
    def is_available(self) -> tuple[bool, str | None]:
        raise NotImplementedError

    @abstractmethod
    def extract(self, path: Path, default_bbox: list[float] | None = None, page: int = 1) -> OCRProviderResult:
        raise NotImplementedError

    def unavailable_result(self, message: str) -> OCRProviderResult:
        return OCRProviderResult(
            provider=self.name,
            available=False,
            error=message,
            supports_bbox=self.supports_bbox,
            supports_confidence=self.supports_confidence,
        )


def elapsed_ms(start: float) -> int:
    return int((time.perf_counter() - start) * 1000)
