from __future__ import annotations

import json
import re
from typing import Any


JSON_OBJECT_RE = re.compile(r"\{.*\}", re.S)


def loads_json_object(content: str) -> dict[str, Any]:
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        match = JSON_OBJECT_RE.search(content)
        if not match:
            raise ValueError(f"Provider returned invalid JSON: {content[:200]}")
        try:
            data = json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Provider returned invalid JSON: {content[:200]}") from exc
    if not isinstance(data, dict):
        raise ValueError("Provider returned JSON that is not an object")
    return data
