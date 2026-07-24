from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path


DEFAULT_OLLAMA_MODEL = "hf.co/sahilchachra/Unlimited-OCR-GGUF:Q4_K_M"


def main() -> int:
    output = Path("artifacts") / "unlimited_ocr_compat.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    image_path = Path("data/real_format_sample/architecture_real_sample.png")
    ollama_model = os.getenv("UNLIMITED_OCR_OLLAMA_MODEL", DEFAULT_OLLAMA_MODEL).strip()
    report: dict[str, object] = {
        "target_model": ollama_model,
        "image": str(image_path),
        "ollama": _check_ollama(image_path, ollama_model),
        "local_files": _check_local_files(),
        "openai_compatible_service": _check_openai_service(image_path),
        "auto_downloaded": False,
    }
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {output}")
    ollama = report["ollama"] if isinstance(report["ollama"], dict) else {}
    service = report["openai_compatible_service"] if isinstance(report["openai_compatible_service"], dict) else {}
    return 0 if ollama.get("compatible") or service.get("compatible") else 1


def _check_ollama(image_path: Path, model: str) -> dict[str, object]:
    base_url = (os.getenv("OLLAMA_BASE_URL") or "http://127.0.0.1:11434").rstrip("/")
    tags = _get_tags(base_url)
    result: dict[str, object] = {"base_url": base_url, "tags": tags, "model_present": False, "compatible": False}
    if not tags.get("ok"):
        return result
    models = tags.get("models") if isinstance(tags.get("models"), list) else []
    result["model_present"] = model in models
    if model not in models:
        result["reason"] = "Unlimited-OCR model is not present in Ollama; skipped image request to avoid implicit download"
        return result
    if not image_path.exists():
        result["reason"] = "test image missing"
        return result
    response = _ollama_generate(base_url, model, image_path)
    result["image_test"] = response
    result["compatible"] = bool(response.get("ok") and str(response.get("response", "")).strip())
    return result


def _check_local_files() -> dict[str, object]:
    model_dir = Path("models/unlimited-ocr")
    expected = ["Unlimited-OCR-Q4_K_M.gguf", "mmproj-Unlimited-OCR-F16.gguf"]
    files = []
    for name in expected:
        path = model_dir / name
        files.append({"name": name, "exists": path.exists(), "size": path.stat().st_size if path.exists() else 0})
    return {"model_dir": str(model_dir), "files": files, "complete": all(item["exists"] for item in files)}


def _check_openai_service(image_path: Path) -> dict[str, object]:
    base_url = os.getenv("UNLIMITED_OCR_BASE_URL", "").strip().rstrip("/")
    model = os.getenv("UNLIMITED_OCR_MODEL", "Unlimited-OCR-Q4_K_M").strip()
    api_key = os.getenv("UNLIMITED_OCR_API_KEY", "")
    if not base_url:
        return {"configured": False, "compatible": False, "reason": "UNLIMITED_OCR_BASE_URL is not configured"}
    if not image_path.exists():
        return {"configured": True, "compatible": False, "reason": "test image missing"}
    response = _openai_compatible_chat(base_url, model, api_key, image_path)
    return {"configured": True, "base_url": base_url, "model": model, "compatible": bool(response.get("ok")), "response": response}


def _get_tags(base_url: str) -> dict[str, object]:
    try:
        with urllib.request.urlopen(f"{base_url}/api/tags", timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
        return {"ok": True, "models": [item.get("name") for item in payload.get("models", [])]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def _ollama_generate(base_url: str, model: str, image_path: Path) -> dict[str, object]:
    image = base64.b64encode(image_path.read_bytes()).decode("ascii")
    prompts = [
        "<|grounding|>Convert the document to markdown.",
        "<|grounding|>OCR this image.",
        "Convert this document image to concise markdown. Return the visible text only.",
    ]
    started = time.time()
    attempts = []
    last_error = ""
    for prompt in prompts:
        body = {
            "model": model,
            "prompt": prompt,
            "images": [image],
            "stream": False,
            "options": {"temperature": 0, "num_predict": 1024},
        }
        attempt_started = time.time()
        try:
            request = urllib.request.Request(
                f"{base_url}/api/generate",
                data=json.dumps(body).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=240) as response:
                payload = json.loads(response.read().decode("utf-8"))
            text = str(payload.get("response", ""))
            attempt = {
                "prompt": prompt,
                "ok": True,
                "elapsed_seconds": round(time.time() - attempt_started, 2),
                "done_reason": payload.get("done_reason"),
                "response": text[:2000],
                "response_length": len(text),
                "has_bbox": "[" in text and "]" in text,
            }
            attempts.append(attempt)
            if text.strip():
                return {
                    "ok": True,
                    "elapsed_seconds": round(time.time() - started, 2),
                    "prompt": prompt,
                    "response": text[:2000],
                    "response_length": len(text),
                    "has_bbox": bool(attempt["has_bbox"]),
                    "attempts": attempts,
                }
        except urllib.error.HTTPError as exc:
            last_error = exc.read().decode("utf-8", errors="ignore")
            attempts.append({"prompt": prompt, "ok": False, "elapsed_seconds": round(time.time() - attempt_started, 2), "error": last_error})
        except Exception as exc:
            last_error = str(exc)
            attempts.append({"prompt": prompt, "ok": False, "elapsed_seconds": round(time.time() - attempt_started, 2), "error": last_error})
    result: dict[str, object] = {"ok": False, "elapsed_seconds": round(time.time() - started, 2), "attempts": attempts}
    if last_error:
        result["error"] = last_error
    else:
        result["error"] = "Ollama image requests completed but returned empty responses for every prompt"
    return result


def _openai_compatible_chat(base_url: str, model: str, api_key: str, image_path: Path) -> dict[str, object]:
    data_url = "data:image/png;base64," + base64.b64encode(image_path.read_bytes()).decode("ascii")
    body = {
        "model": model,
        "messages": [
            {"role": "user", "content": [
                {"type": "text", "text": "Convert this document image to concise markdown. Return visible text only."},
                {"type": "image_url", "image_url": {"url": data_url}},
            ]}
        ],
        "temperature": 0,
    }
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    started = time.time()
    try:
        request = urllib.request.Request(
            f"{base_url}/chat/completions",
            data=json.dumps(body).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=240) as response:
            payload = json.loads(response.read().decode("utf-8"))
        content = payload.get("choices", [{}])[0].get("message", {}).get("content", "")
        return {"ok": True, "elapsed_seconds": round(time.time() - started, 2), "content": str(content)[:2000]}
    except urllib.error.HTTPError as exc:
        return {"ok": False, "elapsed_seconds": round(time.time() - started, 2), "error": exc.read().decode("utf-8", errors="ignore")}
    except Exception as exc:
        return {"ok": False, "elapsed_seconds": round(time.time() - started, 2), "error": str(exc)}


if __name__ == "__main__":
    raise SystemExit(main())
