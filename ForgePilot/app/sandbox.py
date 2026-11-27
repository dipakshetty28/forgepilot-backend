"""Local isolated test runner; NEVER evaluates generated code on the host."""
from __future__ import annotations
import ast
import shutil
import subprocess
import tempfile
from pathlib import Path
from app.schemas import validate_path


def check_edits(changes: list[dict], original: dict[str, str], sample_repo: Path,
                docker_enabled: bool, timeout: int) -> dict:
    syntax_errors = []
    for edit in changes:
        if edit["path"].endswith(".py"):
            try:
                ast.parse(edit["content"], filename=edit["path"])
            except SyntaxError as exc:
                syntax_errors.append(f"{edit['path']}: {exc}")
    if syntax_errors:
        return {"passed": False, "executed": False, "reason": "syntax check failed", "output": "\n".join(syntax_errors)}
    if not docker_enabled:
        return {"passed": True, "executed": False, "reason": "Syntax-only checks; Docker sandbox disabled", "output": "AST parse passed. Unit tests were NOT executed."}
    if not shutil.which("docker"):
        return {"passed": False, "executed": False, "reason": "Docker unavailable", "output": "Install Docker Desktop or disable sandbox locally. PR publishing requires executed checks."}

    with tempfile.TemporaryDirectory(prefix="agent-sandbox-") as work:
        target = Path(work).resolve()
        target.chmod(0o755)  # container runs as nobody, so it must be able to traverse bind mount
        # Only copy bundled demo fixture (no secrets). Live tests use provided source files only.
        if sample_repo.exists():
            for p in sample_repo.rglob("*"):
                if p.is_file() and "__pycache__" not in p.parts:
                    dest = target / p.relative_to(sample_repo)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    dest.write_bytes(p.read_bytes())
                    dest.chmod(0o644)
        else:
            for path, contents in original.items():
                dest = target / validate_path(path)
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_text(contents, encoding="utf-8")
                dest.chmod(0o644)
        for edit in changes:
            destination = (target / validate_path(edit["path"])).resolve()
            if not destination.is_relative_to(target):
                raise ValueError("Sandbox path escape")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(edit["content"], encoding="utf-8")
            destination.chmod(0o644)
        # Do not report success when a repository has no discoverable unittest tests.
        if not any(target.rglob("test_*.py")):
            return {"passed": False, "executed": False, "reason": "no tests discovered",
                    "output": "No test_*.py files were supplied. Add tests to the source selection before publication."}
        # No network, no root privileges, no extra Linux capabilities, read-only filesystem,
        # CPU/memory/PID caps, no host shell, no privileged mode. Image must be pulled beforehand.
        command = [
            "docker", "run", "--rm", "--network", "none", "--read-only",
            "--cap-drop", "ALL", "--security-opt", "no-new-privileges", "--pids-limit", "64",
            "--memory", "384m", "--cpus", "1.0", "--user", "65534:65534",
            "--tmpfs", "/tmp:rw,noexec,nosuid,size=32m", "--mount", f"type=bind,src={target},dst=/work,readonly",
            "--workdir", "/work", "--env", "PYTHONDONTWRITEBYTECODE=1", "--env", "PYTHONPATH=/work",
            "python:3.12-slim", "python", "-m", "unittest", "discover", "-s", "tests", "-v",
        ]
        try:
            proc = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
        except subprocess.TimeoutExpired:
            return {"passed": False, "executed": True, "reason": "sandbox timed out", "output": f"Exceeded {timeout}s"}
        return {"passed": proc.returncode == 0 and "Ran 0 tests" not in (proc.stdout + proc.stderr), "executed": True,
                "reason": "sandbox tests passed" if proc.returncode == 0 else "sandbox tests failed",
                "output": (proc.stdout + "\n" + proc.stderr)[-9000:]}
