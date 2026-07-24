from __future__ import annotations

from pathlib import Path

from gongzhi_review.ocr.windows_provider import WindowsOCRProvider


def test_windows_ocr_provider_reports_availability_or_reason() -> None:
    available, reason = WindowsOCRProvider().is_available()
    assert isinstance(available, bool)
    if not available:
        assert reason


def test_windows_ocr_provider_extracts_real_image_when_available() -> None:
    provider = WindowsOCRProvider()
    available, _ = provider.is_available()
    if not available:
        return
    result = provider.extract(Path("data/real_format_sample/architecture_real_sample.png"))
    assert result.available is True
    assert result.error is None
    assert result.blocks
    assert result.blocks[0].source == "windows_ocr"
    assert result.blocks[0].bbox
