from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any
from urllib.parse import quote

from .settings import CadSettings, load_cad_settings


SUPPORTED_ARTIFACTS = {".step", ".stp", ".stl", ".3mf", ".glb", ".dxf"}
_RUNTIME_PROBE_CACHE: dict[str, tuple[float, bool, str | None, str | None]] = {}
_RUNTIME_PROBE_TTL_SECONDS = 60


class CadBridgeError(RuntimeError):
    pass


class CadConfigurationError(CadBridgeError):
    pass


class CadExecutionError(CadBridgeError):
    def __init__(self, message: str, *, returncode: int, stdout: str, stderr: str):
        super().__init__(message)
        self.returncode = returncode
        self.stdout = stdout
        self.stderr = stderr


class CadBridge:
    """Restricted subprocess bridge to earthtojake/text-to-cad CAD CLIs."""

    def __init__(self, settings: CadSettings | None = None):
        self.settings = settings or load_cad_settings()

    def status(self) -> dict[str, Any]:
        step_cli = self.settings.skill_dir / "scripts" / "step"
        inspect_cli = self.settings.skill_dir / "scripts" / "inspect"
        checks = {
            "skill_dir": self.settings.skill_dir.is_dir(),
            "step_cli": step_cli.is_dir() or step_cli.is_file(),
            "inspect_cli": inspect_cli.is_dir() or inspect_cli.is_file(),
            "python": self.settings.python_executable.is_file(),
        }
        python_version = None
        runtime_imports = False
        runtime_error = None
        if self.settings.enabled and checks["python"]:
            cache_key = str(self.settings.python_executable)
            cached = _RUNTIME_PROBE_CACHE.get(cache_key)
            if cached and time.monotonic() - cached[0] < _RUNTIME_PROBE_TTL_SECONDS:
                _, runtime_imports, python_version, runtime_error = cached
            else:
                runtime_imports, python_version, runtime_error = self._probe_runtime()
                _RUNTIME_PROBE_CACHE[cache_key] = (time.monotonic(), runtime_imports, python_version, runtime_error)
        ready = self.settings.enabled and all(checks.values()) and runtime_imports
        reason = None
        if not self.settings.enabled:
            reason = "CAD integration is disabled. Set CAD_ENABLED=true."
        elif not all(checks.values()):
            reason = "CAD skill files or the isolated Python executable are missing."
        elif not runtime_imports:
            reason = "The CAD Python environment cannot import build123d and cadpy."
        return {
            "enabled": self.settings.enabled,
            "ready": ready,
            "source": "https://github.com/earthtojake/text-to-cad",
            "checks": checks,
            "python_version": python_version,
            "runtime_error": runtime_error,
            "skill_dir": str(self.settings.skill_dir),
            "python_executable": str(self.settings.python_executable),
            "artifact_dir": str(self.settings.artifact_dir),
            "viewer_url": self.settings.viewer_url,
            "reason": reason,
        }

    def _probe_runtime(self) -> tuple[bool, str | None, str | None]:
        python_version = None
        runtime_error = None
        runtime_imports = False
        try:
            probe = subprocess.run(
                [str(self.settings.python_executable), "-c", "import build123d, cadpy, sys; print(sys.version.split()[0])"],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
                check=False,
                env=self._runtime_env(),
            )
            runtime_imports = probe.returncode == 0
            python_version = probe.stdout.strip() or None
            runtime_error = (probe.stderr.strip() or None) if probe.returncode else None
        except (OSError, subprocess.TimeoutExpired) as exc:
            runtime_error = str(exc)
        return runtime_imports, python_version, runtime_error

    def list_artifacts(self) -> list[dict[str, Any]]:
        root = self.settings.artifact_dir
        if not root.exists():
            return []
        return [
            {
                "path": path.relative_to(root).as_posix(),
                "type": path.suffix.lower().lstrip("."),
                "size": path.stat().st_size,
                "viewer_url": self.viewer_link(path),
            }
            for path in sorted(root.rglob("*"))
            if path.is_file() and path.suffix.lower() in SUPPORTED_ARTIFACTS
        ]

    def generate(self, source: str, output: str | None = None, exports: list[str] | None = None) -> dict[str, Any]:
        self._require_ready()
        source_path = self.resolve_artifact(source, {".py"}, must_exist=True)
        args = [source_path.relative_to(self.settings.artifact_dir).as_posix()]
        output_path = source_path.with_suffix(".step")
        if output:
            output_path = self.resolve_artifact(output, {".step", ".stp"}, must_exist=False)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            args += ["-o", output_path.relative_to(self.settings.artifact_dir).as_posix()]
        for export in exports or []:
            if export not in {"stl", "3mf", "glb"}:
                raise CadConfigurationError(f"Unsupported CAD export: {export}")
            args += [f"--{export}", f"{output_path.stem}.{export}"]
        command = self._run("step", args)
        if not output_path.exists() or output_path.stat().st_size == 0:
            raise CadExecutionError(
                f"CAD command completed but did not create {output_path}",
                returncode=command["returncode"],
                stdout=command["stdout"],
                stderr=command["stderr"],
            )
        validation = self.inspect(output_path.relative_to(self.settings.artifact_dir).as_posix())
        return {
            "artifact": output_path.relative_to(self.settings.artifact_dir).as_posix(),
            "viewer_url": self.viewer_link(output_path),
            "command": command,
            "validation": validation,
        }

    def inspect(self, artifact: str) -> dict[str, Any]:
        self._require_ready()
        path = self.resolve_artifact(artifact, {".step", ".stp"}, must_exist=True)
        relative = path.relative_to(self.settings.artifact_dir).as_posix()
        command = self._run("inspect", ["refs", relative, "--facts", "--planes", "--positioning", "--format", "json"])
        return {
            "artifact": relative,
            "viewer_url": self.viewer_link(path),
            "result": self._json_output(command["stdout"]),
            "command": command,
        }

    def resolve_artifact(self, value: str, suffixes: set[str], *, must_exist: bool) -> Path:
        raw = Path(value)
        if raw.is_absolute():
            raise CadConfigurationError("CAD paths must be relative to CAD_ARTIFACT_DIR.")
        root = self.settings.artifact_dir.resolve()
        candidate = (root / raw).resolve()
        if candidate != root and root not in candidate.parents:
            raise CadConfigurationError("CAD path escapes CAD_ARTIFACT_DIR.")
        if candidate.suffix.lower() not in suffixes:
            raise CadConfigurationError(f"CAD path must use one of: {', '.join(sorted(suffixes))}")
        if must_exist and not candidate.is_file():
            raise CadConfigurationError(f"CAD file does not exist: {value}")
        return candidate

    def viewer_link(self, path: Path) -> str | None:
        if not self.settings.viewer_url:
            return None
        relative = path.relative_to(self.settings.artifact_dir).as_posix()
        separator = "&" if "?" in self.settings.viewer_url else "?"
        return f"{self.settings.viewer_url}{separator}file={quote(relative)}"

    def _require_ready(self) -> None:
        status = self.status()
        if not status["ready"]:
            raise CadConfigurationError(status["reason"] or "CAD integration is not ready.")
        self.settings.artifact_dir.mkdir(parents=True, exist_ok=True)

    def _run(self, tool: str, args: list[str]) -> dict[str, Any]:
        cli = self.settings.skill_dir / "scripts" / tool
        command = [str(self.settings.python_executable), str(cli), *args]
        try:
            completed = subprocess.run(
                command,
                cwd=self.settings.artifact_dir,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.settings.timeout_seconds,
                check=False,
                env=self._runtime_env(),
            )
        except subprocess.TimeoutExpired as exc:
            raise CadExecutionError(
                f"CAD {tool} timed out after {self.settings.timeout_seconds}s.",
                returncode=-1,
                stdout=exc.stdout or "",
                stderr=exc.stderr or "",
            ) from exc
        except OSError as exc:
            raise CadConfigurationError(f"Could not start CAD {tool}: {exc}") from exc
        result = {
            "tool": tool,
            "returncode": completed.returncode,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
        }
        if completed.returncode:
            raise CadExecutionError(
                f"CAD {tool} failed with exit code {completed.returncode}.",
                returncode=completed.returncode,
                stdout=completed.stdout,
                stderr=completed.stderr,
            )
        return result

    def _runtime_env(self) -> dict[str, str]:
        env = os.environ.copy()
        runtime_dir = Path(__file__).with_name("runtime")
        current = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = str(runtime_dir) if not current else f"{runtime_dir}{os.pathsep}{current}"
        return env

    @staticmethod
    def _json_output(stdout: str) -> Any:
        text = stdout.strip()
        if not text:
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            for line in reversed(text.splitlines()):
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    continue
        return {"raw": text}
