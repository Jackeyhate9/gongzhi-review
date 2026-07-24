from __future__ import annotations

import argparse
import os
import shutil
from dataclasses import dataclass
from pathlib import Path


MIN_FREE_MULTIPLIER = 2


@dataclass(frozen=True)
class VisionModelPlan:
    name: str
    pull_name: str
    size_bytes: int
    source_url: str
    note: str


VISION_MODELS = {
    "moondream": VisionModelPlan(
        name="moondream",
        pull_name="moondream",
        size_bytes=1_700_000_000,
        source_url="https://ollama.com/library/moondream/tags",
        note="Small Ollama vision model. Best first choice for proving image-input acceptance on CPU/lower VRAM machines.",
    ),
    "llava:7b": VisionModelPlan(
        name="llava:7b",
        pull_name="llava:7b",
        size_bytes=4_700_000_000,
        source_url="https://ollama.com/library/llava/tags",
        note="Larger general vision model. Use after moondream if quality is insufficient.",
    ),
    "llama3.2-vision:11b": VisionModelPlan(
        name="llama3.2-vision:11b",
        pull_name="llama3.2-vision:11b",
        size_bytes=7_800_000_000,
        source_url="https://ollama.com/library/llama3.2-vision/tags",
        note="Instruction-tuned image reasoning model. Heavier option; prefer a machine with enough memory/VRAM.",
    ),
}


def _format_bytes(value: int) -> str:
    gib = value / (1024**3)
    gb = value / (1000**3)
    return f"{value:,} bytes ({gib:.2f} GiB / {gb:.2f} GB)"


def _ollama_model_dir() -> Path:
    configured = os.environ.get("OLLAMA_MODELS")
    if configured:
        return Path(configured)
    return Path.home() / ".ollama" / "models"


def _free_space(path: Path) -> int:
    probe = path
    while not probe.exists() and probe.parent != probe:
        probe = probe.parent
    return shutil.disk_usage(probe).free


def render_plan(model_key: str) -> str:
    plan = VISION_MODELS[model_key]
    model_dir = _ollama_model_dir()
    min_free = plan.size_bytes * MIN_FREE_MULTIPLIER
    free = _free_space(model_dir)
    status = "OK" if free >= min_free else "INSUFFICIENT"
    return "\n".join(
        [
            "Ollama vision model install plan",
            f"Model: {plan.name}",
            f"Source: {plan.source_url}",
            f"Published download size: {_format_bytes(plan.size_bytes)}",
            f"Recommended free disk before pull: {_format_bytes(min_free)}",
            f"Ollama model directory: {model_dir}",
            f"Current free disk near model directory: {_format_bytes(free)} [{status}]",
            f"Note: {plan.note}",
            "",
            "Commands to run manually:",
            f"  ollama pull {plan.pull_name}",
            f"  ollama show {plan.pull_name}",
            "  python scripts/check_ollama_vision_capability.py",
            f"  $env:VISION_MODEL=\"{plan.pull_name}\"",
            "  python scripts/test_ollama_pipeline.py",
            "  python scripts/acceptance_audit.py",
            "",
            "Rollback:",
            f"  ollama rm {plan.pull_name}",
            "  python scripts/check_ollama_vision_capability.py",
            "",
            "This script does not download models. It only prints the plan.",
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Print a safe Ollama vision model install plan without downloading weights.")
    parser.add_argument("--model", default="moondream", choices=sorted(VISION_MODELS))
    args = parser.parse_args()
    print(render_plan(args.model))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
