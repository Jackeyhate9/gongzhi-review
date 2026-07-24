from __future__ import annotations

import json
import subprocess
import time
import urllib.request
from pathlib import Path


def main() -> int:
    output = Path("artifacts") / "ollama_vision_inventory.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    report = _inventory()
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {output}")
    return 0 if report.get("vision_capable_count", 0) else 1


def _inventory() -> dict[str, object]:
    base_url = "http://127.0.0.1:11434"
    report: dict[str, object] = {
        "base_url": base_url,
        "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "ok": False,
        "models": [],
        "vision_capable_count": 0,
    }
    try:
        with urllib.request.urlopen(f"{base_url}/api/tags", timeout=10) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        report["error"] = str(exc)
        return report
    rows = []
    for item in payload.get("models", []):
        name = str(item.get("name", ""))
        show = _ollama_show(name)
        capabilities = _capabilities(show)
        rows.append(
            {
                "name": name,
                "size": item.get("size"),
                "modified_at": item.get("modified_at"),
                "capabilities": capabilities,
                "vision_capable": any(token in capabilities for token in ["vision", "image", "multimodal"]),
            }
        )
    report["ok"] = True
    report["models"] = rows
    report["model_count"] = len(rows)
    report["vision_capable_count"] = sum(1 for row in rows if row["vision_capable"])
    return report


def _ollama_show(model: str) -> str:
    try:
        process = subprocess.run(["ollama", "show", model], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    except Exception as exc:
        return str(exc)
    return process.stdout + "\n" + process.stderr


def _capabilities(show_output: str) -> list[str]:
    capabilities: list[str] = []
    in_section = False
    for raw_line in show_output.splitlines():
        line = raw_line.strip()
        if line == "Capabilities":
            in_section = True
            continue
        if in_section and line:
            if line in {"Parameters", "System", "License", "Model"}:
                break
            capabilities.append(line)
    return capabilities


if __name__ == "__main__":
    raise SystemExit(main())
