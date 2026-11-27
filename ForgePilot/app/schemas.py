from __future__ import annotations
from typing import Literal
from pydantic import BaseModel, Field, field_validator
import re


class NewTask(BaseModel):
    title: str = Field(min_length=6, max_length=120)
    instruction: str = Field(min_length=12, max_length=1600)
    repo: str = Field(default="demo/calculator", max_length=120)
    paths: list[str] = Field(default_factory=list, max_length=10)
    publish_pr: bool = False
    project_id: str | None = None

    @field_validator("repo")
    @classmethod
    def repo_format(cls, repo: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or ".." in repo:
            raise ValueError("repo must be owner/name (example: octocat/Hello-World)")
        return repo

    @field_validator("paths")
    @classmethod
    def safe_paths(cls, paths: list[str]) -> list[str]:
        for path in paths:
            validate_path(path)
        return paths


def validate_path(path: str) -> str:
    if (not path or len(path) > 180 or path.startswith(("/", "\\", ".")) or
        "\\" in path or "//" in path or any(p in ("", ".", "..") for p in path.split("/"))):
        raise ValueError("Unsafe or invalid repository path")
    if any(p.startswith(".") or p.lower() in ("node_modules",) for p in path.split("/")):
        raise ValueError("Protected path")
    if path.lower().endswith((".pem", ".key", ".p12", ".pfx", ".env", ".lock", ".exe", ".dll", ".so", ".sh", ".bat", ".ps1", ".yml", ".yaml")):
        raise ValueError("Executable/config/sensitive file changes are blocked in this reference project")
    return path


class NewProject(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    repo: str = Field(min_length=3, max_length=120)
    base_branch: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=400)

    @field_validator("repo")
    @classmethod
    def valid_repo(cls, value: str) -> str:
        return NewTask.repo_format(value)

    @field_validator("base_branch")
    @classmethod
    def valid_branch(cls, value: str) -> str:
        from app.github_mcp import validate_branch
        return validate_branch(value)


class NewRepositoryProject(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    repository_name: str = Field(min_length=2, max_length=100)
    owner: str = Field(min_length=1, max_length=60)
    description: str = Field(default="", max_length=400)
    private: bool = True
    base_branch: str = Field(default="main", max_length=100)

    @field_validator("repository_name", "owner")
    @classmethod
    def safe_repo_name(cls, value: str) -> str:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+",value) or ".." in value or value.startswith("."):
            raise ValueError("Invalid GitHub owner/repo name")
        return value

    @field_validator("base_branch")
    @classmethod
    def safe_branch(cls, value: str) -> str:
        from app.github_mcp import validate_branch
        return validate_branch(value)


class FileEdit(BaseModel):
    path: str
    content: str = Field(max_length=45000)
    reason: str = Field(min_length=6, max_length=300)

    @field_validator("path")
    @classmethod
    def path_safe(cls, value: str) -> str:
        return validate_path(value)


class ChangeSet(BaseModel):
    summary: str = Field(min_length=8, max_length=500)
    edits: list[FileEdit] = Field(min_length=1, max_length=6)
    tests_to_run: list[str] = Field(default_factory=list, max_length=8)


class FileSelection(BaseModel):
    """Validated function-call arguments returned by repository selection tool."""
    paths: list[str] = Field(min_length=1, max_length=15)

    @field_validator("paths")
    @classmethod
    def valid_selections(cls, paths: list[str]) -> list[str]:
        if len(paths) != len(set(paths)):
            raise ValueError("Duplicate selected path")
        return [validate_path(path) for path in paths]


class Plan(BaseModel):
    objective: str
    steps: list[str] = Field(min_length=2, max_length=7)
    validation: list[str] = Field(min_length=1, max_length=6)
    risks: list[str] = Field(min_length=1, max_length=6)


class Approval(BaseModel):
    approved: bool


class JobResponse(BaseModel):
    id: str
    status: Literal["awaiting_approval", "rejected", "completed", "published", "tests_failed", "failed", "running"]
    created_at: str
    updated_at: str
    task: dict
    state: dict
    events: list[dict]
