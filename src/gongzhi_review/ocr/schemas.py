from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


OCRSource = Literal["pdf_native", "dxf_text", "sidecar", "windows_ocr", "paddle", "unlimited_ocr", "vision", "manual"]


class OCRBlock(BaseModel):
    text: str
    bbox: list[float] = Field(min_length=4, max_length=4)
    confidence: float | None = Field(default=0.7, ge=0, le=1)
    page: int = 1
    source: OCRSource = "sidecar"
    raw_output: dict | None = None


OCRTextBlock = OCRBlock


class OCRProviderResult(BaseModel):
    provider: str
    available: bool
    blocks: list[OCRBlock] = Field(default_factory=list)
    elapsed_ms: int = 0
    error: str | None = None
    warnings: list[str] = Field(default_factory=list)
    supports_bbox: bool = True
    supports_confidence: bool = True
