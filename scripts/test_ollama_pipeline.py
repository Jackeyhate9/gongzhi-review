from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path


def main() -> int:
    output = Path("artifacts") / "ollama_test_report.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    base_url = os.getenv("VISION_BASE_URL") or os.getenv("TEXT_BASE_URL") or os.getenv("OLLAMA_BASE_URL") or "http://127.0.0.1:11434"
    base_url = base_url.rstrip("/")
    text_model = os.getenv("TEXT_MODEL") or os.getenv("OLLAMA_TEXT_MODEL") or os.getenv("OLLAMA_MODEL") or ""
    vision_model = os.getenv("VISION_MODEL") or os.getenv("OLLAMA_VISION_MODEL") or text_model
    image_path = Path("data/real_format_sample/architecture_real_sample.png")
    report: dict[str, object] = {"base_url": base_url, "text_model": text_model, "vision_model": vision_model, "image": str(image_path)}
    report["tags"] = _get_json(f"{base_url}/api/tags")
    report["text"] = _generate(base_url, text_model, "Return JSON: {\"ok\": true, \"summary\": \"local text model test\"}.")
    if image_path.exists():
        report["vision"] = _generate(
            base_url,
            vision_model,
            "Return JSON describing visible drawing text. Use keys ok and observed_text.",
            image_path=image_path,
        )
        report["image_sent"] = True
    else:
        report["vision"] = {"ok": False, "error": "sample image missing"}
        report["image_sent"] = False
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {output}")
    text_ok = bool((report.get("text") or {}).get("ok")) if isinstance(report.get("text"), dict) else False
    vision_ok = bool((report.get("vision") or {}).get("ok")) if isinstance(report.get("vision"), dict) else False
    return 0 if text_ok and vision_ok else 1


def _get_json(url: str) -> dict:
    try:
        with urllib.request.urlopen(url, timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
            models = payload.get("models", [])
            return {"ok": True, "model_count": len(models), "models": [item.get("name") for item in models[:10]]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _generate(base_url: str, model: str, prompt: str, image_path: Path | None = None) -> dict:
    if not model:
        return {"ok": False, "error": "model name is empty"}
    body: dict[str, object] = {"model": model, "prompt": prompt, "format": "json", "stream": False, "options": {"temperature": 0}}
    if image_path:
        body["images"] = [base64.b64encode(image_path.read_bytes()).decode("ascii")]
    started = time.time()
    try:
        request = urllib.request.Request(
            f"{base_url}/api/generate",
            data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=180) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return {"ok": True, "elapsed_seconds": round(time.time() - started, 2), "response": payload.get("response", "")[:2000]}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "elapsed_seconds": round(time.time() - started, 2), "error": exc.read().decode("utf-8", errors="ignore")}
    except Exception as exc:
        return {"ok": False, "elapsed_seconds": round(time.time() - started, 2), "error": str(exc)}


if __name__ == "__main__":
    raise SystemExit(main())
