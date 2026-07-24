from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist" / "launcher"
SPEC = ROOT / "build" / "GongzhiReviewLauncher.spec"


def main() -> int:
    _run(["npm.cmd", "run", "build"])
    if not _has_pyinstaller():
        print("PyInstaller 未安装。请先执行：")
        print(f"  {sys.executable} -m pip install pyinstaller")
        return 2
    DIST.mkdir(parents=True, exist_ok=True)
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onefile",
        "--windowed",
        "--name",
        "GongzhiReviewLauncher",
        "--distpath",
        str(DIST),
        "--workpath",
        str(ROOT / "build" / "pyinstaller"),
        "--specpath",
        str(ROOT / "build"),
        str(ROOT / "scripts" / "run_desktop.py"),
    ]
    _run(cmd)
    _write_manifest()
    exe = DIST / "GongzhiReviewLauncher.exe"
    if not exe.exists():
        raise FileNotFoundError(exe)
    print(f"启动器已生成：{exe}")
    print("模型权重和外部测试图纸没有被加入 EXE。")
    return 0


def _has_pyinstaller() -> bool:
    result = subprocess.run([sys.executable, "-m", "PyInstaller", "--version"], cwd=ROOT, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    if result.returncode == 0:
        print("PyInstaller " + result.stdout.strip())
        return True
    return False


def _write_manifest() -> None:
    manifest = DIST / "release-manifest.txt"
    excluded = [
        "models/unlimited-ocr/*.gguf",
        "Ollama model cache",
        "data/external_test/*.pdf",
        "artifacts/external_test/*.pdf",
    ]
    lines = [
        "GongzhiReviewLauncher.exe",
        "No model weights are bundled.",
        "No external test drawings are bundled.",
        "Runtime project root must contain src/, frontend/dist/, rules/, and local data directories.",
        "",
        "Excluded:",
        *[f"- {item}" for item in excluded],
    ]
    manifest.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _run(cmd: list[str]) -> None:
    print(">> " + " ".join(cmd))
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    result = subprocess.run(cmd, cwd=ROOT, env=env)
    if result.returncode:
        raise SystemExit(result.returncode)


if __name__ == "__main__":
    raise SystemExit(main())
