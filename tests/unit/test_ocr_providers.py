from __future__ import annotations

from pathlib import Path

from gongzhi_review.ocr import OCRBlock, OCRService
from gongzhi_review.ocr.paddle_provider import PaddleOCRProvider
from gongzhi_review.ocr.unlimited_ocr_provider import UnlimitedOCRProvider, UnlimitedOCRResultParser


def test_ocr_block_requires_source_and_bbox() -> None:
    block = OCRBlock(text="A-101", bbox=[1, 2, 3, 4], confidence=0.9, source="sidecar")
    assert block.source == "sidecar"
    assert block.bbox == [1, 2, 3, 4]


def test_paddle_provider_degrades_when_not_installed() -> None:
    provider = PaddleOCRProvider()
    available, reason = provider.is_available()
    if available:
        return
    result = provider.extract(Path("missing.png"), [0, 0, 10, 10])
    assert result.available is False
    assert "paddleocr" in (reason or result.error or "")


def test_ocr_service_sidecar_returns_blocks() -> None:
    path = Path("data/real_format_sample/architecture_real_sample.png")
    blocks, results = OCRService("sidecar").extract(path, [0, 0, 100, 100])
    assert blocks
    assert blocks[0].source == "sidecar"
    assert results[0].provider == "sidecar"


def test_unlimited_ocr_parser_keeps_markdown_semantic_only_without_bbox() -> None:
    parsed = UnlimitedOCRResultParser().parse("# Sheet\nA101 Title Sheet")
    assert parsed.plain_text == "Sheet\nA101 Title Sheet"
    assert parsed.blocks == []
    assert parsed.usable_for_geometry is False
    assert parsed.parse_warnings


def test_unlimited_ocr_parser_returns_blocks_only_for_explicit_bbox() -> None:
    parsed = UnlimitedOCRResultParser().parse("[10, 20, 80, 40] A101 Title Sheet")
    assert len(parsed.blocks) == 1
    assert parsed.blocks[0].source == "unlimited_ocr"
    assert parsed.blocks[0].bbox == [10, 20, 80, 40]


def test_unlimited_ocr_provider_sends_openai_compatible_image(monkeypatch, tmp_path) -> None:
    image = tmp_path / "slice.png"
    image.write_bytes(
        b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
        b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x00IEND\xaeB`\x82"
    )
    monkeypatch.setenv("UNLIMITED_OCR_BASE_URL", "http://local.test/v1")
    monkeypatch.setenv("UNLIMITED_OCR_MODEL", "Unlimited-OCR-Q4_K_M")

    class FakeResponse:
        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def read(self):
            import json

            return json.dumps({"choices": [{"message": {"content": "[1, 2, 3, 4] A101"}}]}).encode("utf-8")

    def fake_urlopen(request, timeout):
        import json

        body = json.loads(request.data.decode("utf-8"))
        assert request.full_url == "http://local.test/v1/chat/completions"
        assert body["model"] == "Unlimited-OCR-Q4_K_M"
        assert body["messages"][0]["content"][1]["image_url"]["url"].startswith("data:image/png;base64,")
        return FakeResponse()

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)

    result = UnlimitedOCRProvider().extract(image)

    assert result.available is True
    assert result.error is None
    assert len(result.blocks) == 1
    assert result.blocks[0].text == "A101"
