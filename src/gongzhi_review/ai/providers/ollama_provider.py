from __future__ import annotations

import os
import base64
from pathlib import Path
from typing import Any

from .mock_provider import MockProvider
from .openai_compatible import _post_json
from .remote_base import RemoteProvider


class OllamaProvider(RemoteProvider):
    name = "ollama"
    supports_vision = True

    def __init__(
        self,
        base_url: str | None = None,
        model: str | None = None,
        vision_model: str | None = None,
        fallback: MockProvider | None = None,
        timeout: float = 20.0,
        max_retries: int = 1,
    ) -> None:
        super().__init__(fallback=fallback, timeout=timeout, max_retries=max_retries)
        self.base_url = (base_url or os.getenv("OLLAMA_BASE_URL") or os.getenv("TEXT_BASE_URL") or "http://127.0.0.1:11434").rstrip("/")
        self.model = model or os.getenv("TEXT_MODEL") or os.getenv("OLLAMA_MODEL") or os.getenv("OLLAMA_TEXT_MODEL") or "llama3.1"
        self.vision_model = vision_model or os.getenv("VISION_MODEL") or os.getenv("OLLAMA_VISION_MODEL") or self.model

    def _complete_json(self, prompt: str, modality: str = "text", image_path: str | None = None) -> dict[str, Any]:
        model = self.vision_model if modality == "vision" else self.model
        body = {
            "model": model,
            "prompt": f"{self.system_prompt}\n{prompt}",
            "format": "json",
            "stream": False,
            "options": {"temperature": 0},
        }
        image = _image_base64(image_path) if modality == "vision" and image_path else None
        if image:
            body["images"] = [image]
        response = _post_json(f"{self.base_url}/api/generate", body, {}, self.timeout)
        return self._loads_json_object(str(response.get("response", "")))


def _image_base64(image_path: str | None) -> str | None:
    if not image_path:
        return None
    path = Path(image_path)
    if not path.exists() and not path.is_absolute():
        path = Path.cwd() / image_path
    if not path.exists() or path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
        return None
    return base64.b64encode(path.read_bytes()).decode("ascii")
