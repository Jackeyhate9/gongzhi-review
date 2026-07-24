from __future__ import annotations

import importlib.util
import sys
from pathlib import Path


SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "vision_model_install_plan.py"
SPEC = importlib.util.spec_from_file_location("vision_model_install_plan", SCRIPT_PATH)
assert SPEC is not None and SPEC.loader is not None
vision_model_install_plan = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = vision_model_install_plan
SPEC.loader.exec_module(vision_model_install_plan)


def test_vision_model_plan_is_explicit_and_non_downloading() -> None:
    models = vision_model_install_plan.VISION_MODELS

    assert models["moondream"].size_bytes == 1_700_000_000
    assert models["llava:7b"].size_bytes == 4_700_000_000
    assert models["llama3.2-vision:11b"].size_bytes == 7_800_000_000
    assert vision_model_install_plan.MIN_FREE_MULTIPLIER >= 2

    rendered = vision_model_install_plan.render_plan("moondream")
    assert "ollama pull moondream" in rendered
    assert "ollama rm moondream" in rendered
    assert "does not download models" in rendered
