"""Deterministic safety review independent of model claims."""
from __future__ import annotations
import ast
import difflib
from app.schemas import ChangeSet, validate_path

BLOCKED_PATTERNS = (
    "subprocess.popen(", "subprocess.run(", "os.system(", "eval(", "exec(",
    "pickle.loads(", "base64.b64decode(", "curl ", "wget ", "token=", "secret_key=",
)


def audit(changes: ChangeSet, original: dict[str, str], max_file_bytes: int) -> dict:
    errors: list[str] = []
    warnings: list[str] = []
    diffs: list[str] = []
    seen: set[str] = set()
    for edit in changes.edits:
        validate_path(edit.path)
        if edit.path in seen:
            errors.append(f"Duplicate path: {edit.path}")
        seen.add(edit.path)
        path_parts = edit.path.lower().split("/")
        if any(part in {"tests", "__tests__"} for part in path_parts[:-1]) or path_parts[-1].startswith("test_"):
            errors.append(f"Test files are read-only for agent changes: {edit.path}")
        if edit.path not in original:
            errors.append(f"Path not loaded as an original source file: {edit.path}")
            continue
        if len(edit.content.encode("utf-8")) > max_file_bytes:
            errors.append(f"Oversized generated file: {edit.path}")
        if edit.content == original[edit.path]:
            warnings.append(f"No change: {edit.path}")
        if edit.path.endswith(".py"):
            try:
                ast.parse(edit.content, filename=edit.path)
            except SyntaxError as exc:
                errors.append(f"Python syntax error in {edit.path}: {exc.msg} line {exc.lineno}")
        low = edit.content.lower()
        for fragment in BLOCKED_PATTERNS:
            if fragment in low and fragment not in original[edit.path].lower():
                errors.append(f"Potentially dangerous addition '{fragment}' in {edit.path}")
        delta = difflib.unified_diff(original[edit.path].splitlines(keepends=True), edit.content.splitlines(keepends=True),
                                     fromfile=f"a/{edit.path}", tofile=f"b/{edit.path}", n=3)
        diffs.append("".join(delta)[:90000])
    return {"passed": not errors, "errors": errors, "warnings": warnings, "diff": "\n".join(diffs), "file_count": len(changes.edits)}
