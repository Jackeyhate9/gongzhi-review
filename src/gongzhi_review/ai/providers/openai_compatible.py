from __future__ import annotations

import json
import os
import base64
import mimetypes
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from .mock_provider import MockProvider
from .remote_base import RemoteProvider


class OpenAICompatibleProvider(RemoteProvider):
    name = "openai"
    supports_vision = True

    def __init__(
        self,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        vision_model: str | None = None,
        fallback: MockProvider | None = None,
        timeout: float = 20.0,
        max_retries: int = 1,
    ) -> None:
        super().__init__(fallback=fallback, timeout=timeout, max_retries=max_retries)
        self.base_url = (base_url or os.getenv("OPENAI_BASE_URL") or "").rstrip("/")
        self.api_key = api_key if api_key is not None else os.getenv("OPENAI_API_KEY", "")
        self.model = model or os.getenv("TEXT_MODEL") or os.getenv("OPENAI_MODEL") or os.getenv("OPENAI_TEXT_MODEL") or "gpt-4o-mini"
        self.vision_model = vision_model or os.getenv("VISION_MODEL") or os.getenv("OPENAI_VISION_MODEL") or self.model

    def _complete_json(self, prompt: str, modality: str = "text", image_path: str | None = None) -> dict[str, Any]:
        if not self.base_url:
            raise ValueError("OPENAI_BASE_URL is not configured")
        if not self.api_key:
            raise ValueError("OPENAI_API_KEY is not configured")
        model = self.vision_model if modality == "vision" else self.model
        user_content: str | list[dict[str, Any]] = prompt
        if modality == "vision" and image_path:
            data_url = _image_data_url(image_path)
            if data_url:
                user_content = [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ]
        body = {
            "model": model,
            "messages": [
                {"role": "system", "content": self.system_prompt},
                {"role": "user", "content": user_content},
            ],
            "temperature": 0,
            "response_format": {"type": "json_object"},
        }
        response = _post_json(f"{self.base_url}/chat/completions", body, {"Authorization": f"Bearer {self.api_key}"}, self.timeout)
        content = response["choices"][0]["message"]["content"]
        return self._loads_json_object(content)


def _post_json(url: str, body: dict[str, Any], headers: dict[str, str], timeout: float) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"HTTP {exc.code}: {detail}") from exc


def _image_data_url(image_path: str) -> str | None:
    path = Path(image_path)
    if not path.exists() and not path.is_absolute():
        path = Path.cwd() / image_path
    if not path.exists() or path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
        return None
    mime_type = mimetypes.guess_type(path.name)[0] or "image/png"
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"
