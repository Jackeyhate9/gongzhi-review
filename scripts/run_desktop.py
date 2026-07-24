from __future__ import annotations

import atexit
import os
import socket
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime
from pathlib import Path
from tkinter import BOTH, END, LEFT, RIGHT, Button, Frame, Tk, messagebox
from tkinter.scrolledtext import ScrolledText


APP_NAME = "GongzhiReview"
HOST = "127.0.0.1"
PORT = int(os.getenv("GONGZHI_PORT", "8010"))
URL = f"http://{HOST}:{PORT}"


def main() -> int:
    app_data = Path(os.getenv("LOCALAPPDATA", Path.home())) / APP_NAME
    log_dir = app_data / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    lock_path = app_data / "launcher.lock"
    log_path = log_dir / f"launcher-{datetime.now():%Y%m%d}.log"
    root_dir = _project_root()

    launcher = Launcher(root_dir, lock_path, log_path)
    launcher.run()
    return 0


class Launcher:
    def __init__(self, root_dir: Path, lock_path: Path, log_path: Path) -> None:
        self.root_dir = root_dir
        self.lock_path = lock_path
        self.log_path = log_path
        self.process: subprocess.Popen[str] | None = None
        self.started_backend = False
        self.window = Tk()
        self.window.title("工智审图 启动器")
        self.window.geometry("760x460")
        self.text = ScrolledText(self.window, height=24)
        self.text.pack(fill=BOTH, expand=True, padx=10, pady=10)
        actions = Frame(self.window)
        actions.pack(fill="x", padx=10, pady=(0, 10))
        Button(actions, text="打开浏览器", command=lambda: webbrowser.open(URL)).pack(side=LEFT)
        Button(actions, text="重新自检", command=lambda: self.threaded(self.self_check)).pack(side=LEFT, padx=8)
        Button(actions, text="退出", command=self.close).pack(side=RIGHT)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        atexit.register(self.cleanup_lock)

    def run(self) -> None:
        self.threaded(self.start)
        self.window.mainloop()

    def threaded(self, target) -> None:
        threading.Thread(target=target, daemon=True).start()

    def start(self) -> None:
        self.log(f"项目目录：{self.root_dir}")
        self.log(f"日志文件：{self.log_path}")
        if not self.acquire_lock():
            self.log("检测到启动器已运行。本次只打开浏览器。")
            webbrowser.open(URL)
            return
        if self.is_healthy():
            self.log(f"后端已在 {URL} 运行，直接打开浏览器。")
            webbrowser.open(URL)
            self.self_check()
            return
        if not self.port_available():
            self.log(f"端口 {PORT} 被占用，但健康检查未通过。请关闭占用进程或修改 GONGZHI_PORT。")
            return
        self.start_backend()
        if self.wait_for_health(timeout=45):
            self.log("后端健康检查通过，打开默认浏览器。")
            webbrowser.open(URL)
            self.self_check()
        else:
            self.log("后端启动超时，请查看上方日志和用户数据目录中的日志文件。")

    def start_backend(self) -> None:
        env = os.environ.copy()
        env.setdefault("GONGZHI_MODE", "competition-demo")
        env.setdefault("TEXT_PROVIDER", "ollama")
        env.setdefault("VISION_PROVIDER", "ollama")
        env.setdefault("TEXT_MODEL", "qwen3.6-35b-ts:latest")
        env.setdefault("VISION_MODEL", "moondream")
        env.setdefault("UNLIMITED_OCR_OLLAMA_MODEL", "unlimitedocrlocal:latest")
        cmd = [
            sys.executable,
            "-m",
            "uvicorn",
            "gongzhi_review.web:app",
            "--app-dir",
            "src",
            "--host",
            HOST,
            "--port",
            str(PORT),
        ]
        started = time.perf_counter()
        self.log("启动后端：" + " ".join(cmd))
        self.process = subprocess.Popen(
            cmd,
            cwd=self.root_dir,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_creation_flags(),
        )
        self.started_backend = True
        self.threaded(self.pipe_backend_logs)
        self.log(f"冷启动计时开始：{round((time.perf_counter() - started) * 1000)} ms")

    def pipe_backend_logs(self) -> None:
        if not self.process or not self.process.stdout:
            return
        for line in self.process.stdout:
            self.log("[backend] " + line.rstrip())

    def self_check(self) -> None:
        try:
            data = _request_json(f"{URL}/api/system/self-check", timeout=20)
        except Exception as exc:
            self.log(f"系统自检失败：{exc}")
            return
        self.log(f"系统自检：overall={data.get('overall')} mode={data.get('mode')}")
        for item in data.get("checks", []):
            self.log(f" - {item.get('label')}: {item.get('status')} | {item.get('message')} | 建议：{item.get('suggestion')}")

    def wait_for_health(self, timeout: int) -> bool:
        deadline = time.time() + timeout
        while time.time() < deadline:
            if self.is_healthy():
                return True
            time.sleep(1)
        return False

    def is_healthy(self) -> bool:
        try:
            _request_json(f"{URL}/api/system/self-check", timeout=3)
            return True
        except Exception:
            return False

    def port_available(self) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(1)
            return sock.connect_ex((HOST, PORT)) != 0

    def acquire_lock(self) -> bool:
        if self.lock_path.exists() and not self.port_available():
            return False
        self.lock_path.write_text(str(os.getpid()), encoding="utf-8")
        return True

    def cleanup_lock(self) -> None:
        try:
            if self.lock_path.exists() and self.lock_path.read_text(encoding="utf-8").strip() == str(os.getpid()):
                self.lock_path.unlink()
        except OSError:
            pass

    def close(self) -> None:
        should_close = False
        if self.started_backend and self.process and self.process.poll() is None:
            should_close = messagebox.askyesno("退出", "是否同时关闭工智审图后端服务？")
        if should_close and self.process:
            self.log("正在关闭后端...")
            self.process.terminate()
            try:
                self.process.wait(timeout=8)
            except subprocess.TimeoutExpired:
                self.process.kill()
        self.cleanup_lock()
        self.window.destroy()

    def log(self, message: str) -> None:
        line = f"[{datetime.now():%H:%M:%S}] {message}"
        self.window.after(0, lambda: self._append(line))
        with self.log_path.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")

    def _append(self, line: str) -> None:
        self.text.insert(END, line + "\n")
        self.text.see(END)


def _request_json(url: str, timeout: int) -> dict:
    with urllib.request.urlopen(url, timeout=timeout) as response:
        import json

        return json.loads(response.read().decode("utf-8"))


def _project_root() -> Path:
    env_root = os.getenv("GONGZHI_ROOT")
    if env_root:
        return Path(env_root).resolve()
    if getattr(sys, "frozen", False):
        start = Path(sys.executable).resolve().parent
    else:
        start = Path(__file__).resolve().parents[1]
    for candidate in [start, *start.parents]:
        if (candidate / "src" / "gongzhi_review").exists() and (candidate / "frontend" / "dist").exists():
            return candidate
    return start


def _creation_flags() -> int:
    if os.name == "nt":
        return subprocess.CREATE_NO_WINDOW
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except urllib.error.URLError as exc:
        print(exc)
        raise
