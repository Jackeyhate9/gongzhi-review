from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gongzhi_review.pipeline import run_demo_pipeline


def main() -> int:
    state, rules, report = run_demo_pipeline(ROOT / "data" / "demo_project", ROOT / "rules", ROOT / "artifacts")
    print(f"project={state.project_id}")
    print(f"drawings={len(state.drawings)} objects={len(state.objects)} rules={len(rules)} issues={len(state.issues)}")
    print(f"report={report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

