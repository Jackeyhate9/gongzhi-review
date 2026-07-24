from __future__ import annotations

import json
import time
from pathlib import Path

from .base import OCRProvider, elapsed_ms
from .schemas import OCRBlock, OCRProviderResult


def is_ocr_sidecar(path: Path) -> bool:
    name = path.name.lower()
    return name.endswith(".ocr.json") or name.endswith(".ocr.txt")


def sidecar_candidates(path: Path) -> list[Path]:
    return [
        path.with_suffix(".ocr.json"),
        Path(str(path) + ".ocr.json"),
        path.with_suffix(".ocr.txt"),
        Path(str(path) + ".ocr.txt"),
    ]


class SidecarOCRProvider(OCRProvider):
    name = "sidecar"

    def is_available(self) -> tuple[bool, str | None]:
        return True, None

    def extract(self, path: Path, default_bbox: list[float] | None = None, page: int = 1) -> OCRProviderResult:
        start = time.perf_counter()
        for candidate in sidecar_candidates(path):
            if not candidate.exists():
                continue
            try:
                blocks = _read_sidecar(candidate, default_bbox or [0, 0, 100, 100], page)
            except Exception as exc:
                return OCRProviderResult(
                    provider=self.name,
                    available=True,
                    elapsed_ms=elapsed_ms(start),
                    error=f"sidecar read failed: {exc}",
                )
            return OCRProviderResult(provider=self.name, available=True, blocks=blocks, elapsed_ms=elapsed_ms(start))
        return OCRProviderResult(provider=self.name, available=True, elapsed_ms=elapsed_ms(start), warnings=["no sidecar file"])


def _read_sidecar(candidate: Path, default_bbox: list[float], page: int) -> list[OCRBlock]:
    if candidate.name.lower().endswith(".json"):
        raw = json.loads(candidate.read_text(encoding="utf-8"))
        blocks = raw.get("blocks", raw if isinstance(raw, list) else [])
        result: list[OCRBlock] = []
        for block in blocks:
            if not isinstance(block, dict) or not block.get("text"):
                continue
            payload = {
                **block,
                "source": block.get("source") or "sidecar",
                "raw_output": block.get("raw_output") or {"sidecar": str(candidate)},
            }
            result.append(OCRBlock.model_validate(payload))
        return result
    text = candidate.read_text(encoding="utf-8").strip()
    if not text:
        return []
    return [
        OCRBlock(
            text=text,
            bbox=default_bbox,
            confidence=0.65,
            page=page,
            source="sidecar",
            raw_output={"sidecar": str(candidate)},
        )
    ]


def load_sidecar_ocr(path: Path, default_bbox: list[float] | None = None) -> list[OCRBlock]:
    return SidecarOCRProvider().extract(path, default_bbox).blocks
