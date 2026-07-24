from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class ProviderCallLogger:
    def __init__(self, path: Path | None = None, max_bytes: int | None = None) -> None:
        self.path = path or Path("artifacts") / "provider_calls.jsonl"
        self.max_bytes = max_bytes if max_bytes is not None else int(os.getenv("PROVIDER_CALL_LOG_MAX_BYTES", str(2 * 1024 * 1024)))

    def log(self, event: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._rotate_if_needed()
        payload = {"ts": datetime.now(timezone.utc).isoformat(), **event}
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")

    def _rotate_if_needed(self) -> None:
        if self.max_bytes <= 0 or not self.path.exists() or self.path.stat().st_size < self.max_bytes:
            return
        rotated = self.path.with_suffix(self.path.suffix + ".1")
        try:
            if rotated.exists():
                rotated.unlink()
            self.path.replace(rotated)
        except OSError:
            # Logging must never break model calls; if Windows has the file open,
            # keep appending and let the next call try rotation again.
            pass
