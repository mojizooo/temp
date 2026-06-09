from __future__ import annotations

import ast
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from react_agent.app.settings import AppSettings
from react_agent.utils import ensure_inside


@dataclass(slots=True)
class SandboxRunResult:
    status: str
    returncode: int
    stdout_path: Path
    stderr_path: Path
    warnings: list[str]
    error: str | None = None


class SandboxRunner:
    def __init__(self, settings: AppSettings):
        self.settings = settings

    def static_scan(self, script_path: Path) -> list[str]:
        tree = ast.parse(script_path.read_text(encoding="utf-8"))
        issues: list[str] = []
        allowed = set(self.settings.allowed_script_imports)
        denied_calls = {"eval", "exec", "compile", "__import__"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    root = alias.name.split(".")[0]
                    if root not in allowed:
                        issues.append(f"import {root} is not allowed")
            elif isinstance(node, ast.ImportFrom):
                root = (node.module or "").split(".")[0]
                if root != "__future__" and root not in allowed:
                    issues.append(f"from {root} import ... is not allowed")
            elif isinstance(node, ast.Call):
                if isinstance(node.func, ast.Name) and node.func.id in denied_calls:
                    issues.append(f"call {node.func.id} is not allowed")
                if isinstance(node.func, ast.Attribute):
                    text = f"{getattr(node.func.value, 'id', '')}.{node.func.attr}"
                    if text in {"os.system", "shutil.rmtree", "subprocess.run", "subprocess.Popen"}:
                        issues.append(f"call {text} is not allowed")
        return issues

    def run(self, case_id: str, script_path: Path, args: list[str] | None = None) -> SandboxRunResult:
        root = (self.settings.cases_dir / case_id / "artifacts").resolve()
        script = ensure_inside(script_path, root)
        logs = root / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        stdout_path = logs / f"{script.stem}_stdout.txt"
        stderr_path = logs / f"{script.stem}_stderr.txt"
        issues = self.static_scan(script)
        if issues:
            stdout_path.write_text("", encoding="utf-8")
            stderr_path.write_text("\n".join(issues), encoding="utf-8")
            return SandboxRunResult("rejected", 1, stdout_path, stderr_path, issues, error="static scan rejected script")
        command = [sys.executable, str(script)] + (args or [])
        try:
            completed = subprocess.run(
                command,
                cwd=root,
                capture_output=True,
                text=True,
                timeout=self.settings.sandbox_timeout_seconds,
                check=False,
            )
            stdout_path.write_text(completed.stdout, encoding="utf-8")
            stderr_path.write_text(completed.stderr, encoding="utf-8")
            status = "ok" if completed.returncode == 0 else "error"
            return SandboxRunResult(status, completed.returncode, stdout_path, stderr_path, [])
        except subprocess.TimeoutExpired as exc:
            stdout_path.write_text(exc.stdout or "", encoding="utf-8")
            stderr_path.write_text(exc.stderr or "sandbox timeout", encoding="utf-8")
            return SandboxRunResult("timeout", 124, stdout_path, stderr_path, [], error="timeout")
