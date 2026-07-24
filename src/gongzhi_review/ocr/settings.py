from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel


OCRProviderName = Literal["sidecar", "windows-ocr", "paddle", "unlimited-ocr", "vision", "auto"]
OCR_SETTINGS_PATH = Path("artifacts") / "ocr_settings.json"


class OCRSettings(BaseModel):
    provider: OCRProviderName = "auto"


class OCRSettingsUpdate(BaseModel):
    provider: OCRProviderName


def load_ocr_settings() -> OCRSettings:
    provider = (os.getenv("OCR_PROVIDER") or "").strip().lower()
    settings = OCRSettings(provider=provider if provider in {"sidecar", "windows-ocr", "paddle", "unlimited-ocr", "vision", "auto"} else "auto")
    if OCR_SETTINGS_PATH.exists() and not provider:
        data = json.loads(OCR_SETTINGS_PATH.read_text(encoding="utf-8"))
        settings = settings.model_copy(update=data)
    return settings


def save_ocr_settings(update: OCRSettingsUpdate) -> OCRSettings:
    settings = OCRSettings(provider=update.provider)
    OCR_SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    OCR_SETTINGS_PATH.write_text(settings.model_dump_json(indent=2), encoding="utf-8")
    return settings
