from __future__ import annotations

import argparse
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description="Clean regenerable files while preserving competition demo deliverables.")
    parser.add_argument("--apply", action="store_true", help="Delete files. Without this flag the script only prints the plan.")
    args = parser.parse_args()
    targets = collect_targets()
    total = sum(path.stat().st_size for path in targets if path.is_file())
    dirs = [path for path in targets if path.is_dir()]
    files = [path for path in targets if path.is_file()]
    print(f"cleanup_targets={len(targets)} files={len(files)} dirs={len(dirs)} file_bytes={total}")
    for path in targets[:80]:
        print(path.relative_to(ROOT))
    if len(targets) > 80:
        print(f"... {len(targets) - 80} more")
    if not args.apply:
        print("dry_run=true")
        return 0
    for path in sorted(targets, key=lambda item: len(item.parts), reverse=True):
        if not _inside_root(path):
            raise RuntimeError(f"Refusing to remove outside workspace: {path}")
        if path.is_dir():
            shutil.rmtree(path, ignore_errors=True)
        elif path.exists():
            path.unlink()
    print("deleted=true")
    return 0


def collect_targets() -> list[Path]:
    targets: list[Path] = []
    for relative in [".pytest_cache", "build"]:
        path = ROOT / relative
        if path.exists():
            targets.append(path)
    targets.extend(ROOT.rglob("__pycache__"))
    targets.extend((ROOT / "artifacts").glob("upload-*_report.*"))
    targets.extend((ROOT / "artifacts" / "projects").glob("upload-*.json"))
    targets.extend((ROOT / "artifacts" / "uploads").glob("upload-*"))
    targets.extend((ROOT / "artifacts" / "evidence").glob("upload-*"))
    targets.extend((ROOT / "artifacts" / "evidence_slices").glob("upload-*"))
    targets.extend((ROOT / "artifacts").glob("vite-dev.*.log"))
    for relative in ["artifacts/tmp-win-ocr-test.ps1"]:
        path = ROOT / relative
        if path.exists():
            targets.append(path)
    return sorted(set(targets))


def _inside_root(path: Path) -> bool:
    try:
        path.resolve().relative_to(ROOT.resolve())
        return True
    except ValueError:
        return False


if __name__ == "__main__":
    raise SystemExit(main())
