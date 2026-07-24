from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

from pydantic import BaseModel, Field

from .base import OCRProvider, elapsed_ms
from .schemas import OCRBlock, OCRProviderResult


class UnlimitedOCRResult(BaseModel):
    markdown: str = ""
    plain_text: str = ""
    blocks: list[OCRBlock] = Field(default_factory=list)
    has_grounding: bool = False
    coordinate_system: str | None = None
    parse_warnings: list[str] = Field(default_factory=list)
    usable_for_geometry: bool = False


class UnlimitedOCRResultParser:
    def parse(self, text: str, page: int = 1) -> UnlimitedOCRResult:
        plain = _markdown_to_plain_text(text)
        warnings: list[str] = []
        blocks = _parse_grounded_blocks(text, page)
        has_grounding = bool(blocks) or "<|ref|>" in text or "<|box|>" in text or "grounding" in text.lower()
        if plain and not has_grounding:
            warnings.append("no trusted grounding tokens or coordinates found; text is semantic only")
        if has_grounding and not blocks:
            warnings.append("grounding markers were present, but no trusted bbox blocks could be parsed")
        return UnlimitedOCRResult(
            markdown=text,
            plain_text=plain,
            blocks=blocks,
            has_grounding=has_grounding,
            coordinate_system=None,
            parse_warnings=warnings,
            usable_for_geometry=bool(blocks),
        )


class UnlimitedOCRProvider(OCRProvider):
    name = "unlimited-ocr"
    supports_bbox = False
    supports_confidence = False

    def __init__(self, parser: UnlimitedOCRResultParser | None = None) -> None:
        self.parser = parser or UnlimitedOCRResultParser()

    def is_available(self) -> tuple[bool, str | None]:
        ollama_model = os.getenv("UNLIMITED_OCR_OLLAMA_MODEL", "").strip()
        if ollama_model:
            return True, None
        base_url = os.getenv("UNLIMITED_OCR_BASE_URL", "").strip()
        if not base_url:
            return False, "UNLIMITED_OCR_BASE_URL or UNLIMITED_OCR_OLLAMA_MODEL is not configured"
        return True, None

    def extract(self, path: Path, default_bbox: list[float] | None = None, page: int = 1) -> OCRProviderResult:
        available, reason = self.is_available()
        if not available:
            return self.unavailable_result(reason or "unlimited-ocr unavailable")
        start = time.perf_counter()
        image_path = _image_path(path, page)
        if image_path is None:
            return OCRProviderResult(
                provider=self.name,
                available=True,
                elapsed_ms=elapsed_ms(start),
                error="Unlimited-OCR requires a raster image or renderable PDF page",
                supports_bbox=False,
                supports_confidence=False,
            )
        try:
            content = _request_ocr(image_path)
            parsed = self.parser.parse(content, page=page)
            warnings = parsed.parse_warnings[:]
            if parsed.plain_text and not parsed.blocks:
                warnings.append(f"semantic_text_preview={parsed.plain_text[:240]}")
            return OCRProviderResult(
                provider=self.name,
                available=True,
                blocks=parsed.blocks,
                elapsed_ms=elapsed_ms(start),
                warnings=warnings,
                supports_bbox=parsed.usable_for_geometry,
                supports_confidence=False,
            )
        except Exception as exc:
            return OCRProviderResult(
                provider=self.name,
                available=True,
                elapsed_ms=elapsed_ms(start),
                error=str(exc),
                supports_bbox=False,
                supports_confidence=False,
            )


def _request_ocr(image_path: Path) -> str:
    ollama_model = os.getenv("UNLIMITED_OCR_OLLAMA_MODEL", "").strip()
    if ollama_model:
        return _request_ollama(image_path, ollama_model)
    return _request_openai_compatible(image_path)


def _markdown_to_plain_text(markdown: str) -> str:
    lines = []
    for line in markdown.splitlines():
        clean = line.strip().strip("#").strip("*").strip()
        if clean:
            lines.append(clean)
    return "\n".join(lines)


def _parse_grounded_blocks(text: str, page: int) -> list[OCRBlock]:
    blocks: list[OCRBlock] = []
    patterns = [
        re.compile(r"\[\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*\]\s*[:：-]?\s*([^\n<]+)"),
        re.compile(r"<\|box\|>\s*\[?\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*,\s*(\d+(?:\.\d+)?)\s*\]?\s*<\|ref\|>\s*([^\n<]+)"),
    ]
    for pattern in patterns:
        for match in pattern.finditer(text):
            bbox = [float(match.group(i)) for i in range(1, 5)]
            label = match.group(5).strip()
            if label and _valid_bbox(bbox):
                blocks.append(
                    OCRBlock(
                        text=label,
                        bbox=bbox,
                        confidence=None,
                        page=page,
                        source="unlimited_ocr",
                        raw_output={"matched": match.group(0)},
                    )
                )
    return blocks


def _valid_bbox(bbox: list[float]) -> bool:
    return len(bbox) == 4 and bbox[2] > bbox[0] and bbox[3] > bbox[1]


def _image_path(path: Path, page: int) -> Path | None:
    if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"} and path.exists():
        return path
    if path.suffix.lower() != ".pdf":
        return None
    try:
        import fitz

        output_dir = Path("artifacts") / "ocr_rendered"
        output_dir.mkdir(parents=True, exist_ok=True)
        output = output_dir / f"{path.stem}-unlimited-page-{page}.png"
        with fitz.open(path) as doc:
            page_index = max(0, min(page - 1, doc.page_count - 1))
            pixmap = doc[page_index].get_pixmap(matrix=fitz.Matrix(2, 2), alpha=False)
            pixmap.save(output)
        return output
    except Exception:
        return None


def _request_openai_compatible(image_path: Path) -> str:
    base_url = os.getenv("UNLIMITED_OCR_BASE_URL", "").strip().rstrip("/")
    model = os.getenv("UNLIMITED_OCR_MODEL", "Unlimited-OCR-Q4_K_M").strip()
    api_key = os.getenv("UNLIMITED_OCR_API_KEY", "")
    if not base_url:
        raise ValueError("UNLIMITED_OCR_BASE_URL is not configured")
    data_url = _image_data_url(image_path)
    body = {
        "model": model,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "<|grounding|>Convert the document to markdown. Preserve any grounding coordinates if available."},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            }
        ],
        "temperature": 0,
    }
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = urllib.request.Request(
        f"{base_url}/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=240) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc
    return str(payload.get("choices", [{}])[0].get("message", {}).get("content", ""))


def _request_ollama(image_path: Path, model: str) -> str:
    base_url = (os.getenv("OLLAMA_BASE_URL") or os.getenv("UNLIMITED_OCR_OLLAMA_BASE_URL") or "http://127.0.0.1:11434").strip().rstrip("/")
    image = base64.b64encode(image_path.read_bytes()).decode("ascii")
    prompts = [
        os.getenv("UNLIMITED_OCR_PROMPT", "").strip(),
        "<|grounding|>Convert the document to markdown.",
        "<|grounding|>OCR this image.",
    ]
    errors: list[str] = []
    for prompt in [item for item in prompts if item]:
        body = {
            "model": model,
            "prompt": prompt,
            "images": [image],
            "stream": False,
            "options": {"temperature": 0, "num_predict": 1024},
        }
        request = urllib.request.Request(
            f"{base_url}/api/generate",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=240) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            errors.append(f"{prompt}: HTTP {exc.code}: {detail}")
            continue
        content = str(payload.get("response", ""))
        if content.strip():
            return content
        errors.append(f"{prompt}: empty response")
    raise RuntimeError("; ".join(errors) or "Unlimited-OCR Ollama request returned no usable response")


def _image_data_url(path: Path) -> str:
    mime_type = mimetypes.guess_type(path.name)[0] or "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"
