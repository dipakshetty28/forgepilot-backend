"""GitHub-only MCP adapter: allowlisted, explicit tools, read/write split.

The backend (not the LLM) selects exact MCP tool names and arguments. Source
files remain untrusted data. All GitHub operations in live mode use MCP; there
is deliberately no REST transport or automatic write fallback.
"""
from __future__ import annotations

import asyncio
import base64
import json
import re
from typing import Any
from urllib.parse import urlparse

from app.schemas import validate_path
from app.telemetry import span


class GitHubMCPError(RuntimeError):
    """A GitHub MCP operation failed; caller should not retry writes blindly."""


READ_TOOLS = frozenset({"get_repository_tree", "get_file_contents"})
WRITE_TOOLS = frozenset({"create_branch", "push_files", "create_pull_request", "create_repository"})
DEFAULT_MCP_URL = "https://api.githubcopilot.com/mcp/"


def validate_branch(branch: str) -> str:
    """Allow conventional base branch names; refuse branch-expression tricks."""
    if not (1 <= len(branch) <= 100) or not re.fullmatch(r"[A-Za-z0-9_./-]+", branch):
        raise ValueError("Invalid GITHUB_BASE_BRANCH")
    if (branch.startswith(("/", "-", ".")) or branch.endswith(("/", "."))
            or ".." in branch or "//" in branch or "/." in branch or ".lock" in branch):
        raise ValueError("Invalid GITHUB_BASE_BRANCH")
    return branch


def validate_mcp_url(url: str, allow_custom: bool = False) -> str:
    """Prevent accidental credentials being sent to arbitrary MCP endpoints."""
    parsed = urlparse(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("GITHUB_MCP_URL must be a clean HTTPS URL")
    if not allow_custom and url.rstrip("/") != DEFAULT_MCP_URL.rstrip("/"):
        raise ValueError("Custom MCP endpoints require ALLOW_CUSTOM_MCP_SERVER=true")
    return url.rstrip("/") + "/"


def _parsed(raw: Any) -> Any:
    """Normalize ToolMessage, MCP text/resources and structured output."""
    # LangChain tools return ToolMessage objects, not only dict/list/str.
    if not isinstance(raw, (str, list, dict)) and hasattr(raw, "content"):
        if getattr(raw, "status", "success") == "error":
            raise GitHubMCPError("GitHub MCP returned a tool error")
        artifact = getattr(raw, "artifact", None)
        if isinstance(artifact, (dict, list)):
            try:
                return _parsed(artifact)
            except GitHubMCPError:
                raise
        return _parsed(raw.content)
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except (ValueError, TypeError):
            return raw
    if isinstance(raw, list):
        # A get_file_contents result can contain a status text followed by an
        # embedded text resource; prefer the latter when present.
        for item in reversed(raw):
            if isinstance(item, dict) and isinstance(item.get("resource"), dict):
                resource = item["resource"]
                if isinstance(resource.get("text"), str):
                    return resource["text"]
        contents = [_parsed(block["text"]) for block in raw if isinstance(block, dict) and isinstance(block.get("text"), str)]
        if len(contents) == 1:
            return contents[0]
        for x in reversed(contents):
            if isinstance(x, (dict, list)):
                return x
        return contents[-1] if contents else raw
    if isinstance(raw, dict):
        if raw.get("isError") is True or raw.get("status") == "error":
            raise GitHubMCPError("GitHub MCP returned a tool execution error")
        # Some protocol versions return a JSON-RPC result wrapper.
        if isinstance(raw.get("structuredContent"), (dict, list)):
            return _parsed(raw["structuredContent"])
        if "content" in raw and isinstance(raw["content"], list) and raw.get("type") != "file":
            return _parsed(raw["content"])
    return raw


def _file_text(raw: Any, path: str, max_bytes: int) -> str:
    """Decode UTF-8 content; never return diagnostic metadata as source code."""
    obj = _parsed(raw)
    if isinstance(obj, dict):
        if obj.get("type") == "dir" or isinstance(obj.get("entries"), list):
            raise GitHubMCPError(f"Expected a file, got a directory: {path}")
        if obj.get("encoding") == "base64" and isinstance(obj.get("content"), str):
            try:
                value = base64.b64decode(obj["content"], validate=False).decode("utf-8")
            except (ValueError, UnicodeDecodeError) as exc:
                raise GitHubMCPError(f"File is not UTF-8 text: {path}") from exc
        elif isinstance(obj.get("text"), str):
            value = obj["text"]
        elif isinstance(obj.get("content"), str):
            value = obj["content"]
        else:
            raise GitHubMCPError(f"MCP did not return readable text for {path}")
    elif isinstance(obj, str):
        # An embedded text resource is plain text even when it starts with '{'.
        value = obj
    else:
        raise GitHubMCPError(f"MCP did not return readable text for {path}")
    if len(value.encode("utf-8")) > max_bytes:
        raise GitHubMCPError(f"File too large: {path}")
    return value


def _pr_url(raw: Any, repo: str) -> str:
    obj = _parsed(raw)
    if isinstance(obj, dict):
        for key in ("html_url", "url"):
            value = obj.get(key)
            if isinstance(value, str) and re.fullmatch(r"https://github\.com/[^/]+/[^/]+/pull/\d+", value):
                if value.split("/pull/")[0].casefold() == f"https://github.com/{repo}".casefold():
                    return value
        for key in ("pull_request", "result"):
            if isinstance(obj.get(key), dict):
                return _pr_url(obj[key], repo)
    if isinstance(obj, str):
        match = re.search(r"https://github\.com/[\w.-]+/[\w.-]+/pull/\d+", obj)
        if match and match.group(0).split("/pull/")[0].casefold() == f"https://github.com/{repo}".casefold():
            return match.group(0)
    raise GitHubMCPError("MCP created a PR but its URL could not be confirmed; inspect GitHub before retrying")


class GitHubMCPClient:
    """Synchronous boundary for the existing FastAPI/LangGraph sync engine.

    All external I/O uses MultiServerMCPClient, not GitHub REST. FastAPI invokes
    synchronous route handlers in a worker thread, so asyncio.run is safe here.
    """

    def __init__(self, token: str, allowlist: set[str], *, base_branch: str = "main",
                 mcp_url: str = DEFAULT_MCP_URL, allow_custom_server: bool = False):
        self.token = token
        self.allowlist = {r.lower() for r in allowlist}
        self.base_branch = validate_branch(base_branch)
        self.mcp_url = validate_mcp_url(mcp_url, allow_custom_server)

    def verify(self, repo: str) -> tuple[str, str]:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or ".." in repo:
            raise GitHubMCPError("Invalid repository; use owner/name")
        if repo.lower() not in self.allowlist:
            raise GitHubMCPError("Repository is not in GITHUB_REPO_ALLOWLIST")
        return tuple(repo.split("/", 1))

    def _connection(self, *, write: bool) -> dict:
        if not self.token:
            raise GitHubMCPError("GITHUB_TOKEN is missing")
        tools = WRITE_TOOLS if write else READ_TOOLS
        return {
            "transport": "http",
            "url": self.mcp_url if write else self.mcp_url.rstrip("/") + "/readonly",
            "headers": {
                "Authorization": f"Bearer {self.token}",
                "X-MCP-Toolsets": "repos,git,pull_requests",
                "X-MCP-Tools": ",".join(sorted(tools)),
                "X-MCP-Readonly": "false" if write else "true",
            },
        }

    async def _invoke_async(self, name: str, args: dict, *, write: bool) -> Any:
        try:
            from langchain_mcp_adapters.client import MultiServerMCPClient
        except ImportError as exc:
            raise GitHubMCPError("Install requirements.txt to enable GitHub MCP integration") from exc
        client = MultiServerMCPClient({"github": self._connection(write=write)}, handle_tool_errors=False)
        available = {tool.name: tool for tool in await client.get_tools()}
        if name not in available:
            raise GitHubMCPError(f"Required GitHub MCP tool unavailable: {name}")
        return await available[name].ainvoke(args)

    def _call(self, name: str, args: dict, *, write: bool = False) -> Any:
        if name not in (WRITE_TOOLS if write else READ_TOOLS):
            raise GitHubMCPError(f"MCP tool blocked by local policy: {name}")
        try:
            with span("github.mcp_tool", tool=name, write=write):
                return asyncio.run(self._invoke_async(name, args, write=write))
        except GitHubMCPError:
            raise
        except Exception as exc:
            # Never reflect headers, token, request URL, or server error bodies.
            raise GitHubMCPError(f"GitHub MCP tool {name} failed ({type(exc).__name__}); check credentials and permissions") from None

    def discover_read_tools(self) -> list[str]:
        async def discover():
            from langchain_mcp_adapters.client import MultiServerMCPClient
            client = MultiServerMCPClient({"github": self._connection(write=False)}, handle_tool_errors=False)
            return [tool.name for tool in await client.get_tools()]
        return asyncio.run(discover())

    def default_branch(self, repo: str) -> str:
        self.verify(repo)
        # This is the operator-configured base branch, NOT automatic detection.
        return self.base_branch

    def list_paths(self, repo: str, branch: str, limit: int = 6) -> list[str]:
        owner, name = self.verify(repo)
        validate_branch(branch)
        raw = self._call("get_repository_tree", {"owner": owner, "repo": name,
                       "tree_sha": branch, "recursive": True})
        data = _parsed(raw)
        if isinstance(data, dict) and isinstance(data.get("result"), dict):
            data = data["result"]
        if not isinstance(data, dict) or not isinstance(data.get("tree"), list):
            raise GitHubMCPError("GitHub MCP returned an unexpected repository tree")
        if data.get("truncated"):
            raise GitHubMCPError("Repository tree truncated; specify file paths explicitly")
        candidates = []
        for entry in data["tree"]:
            if not isinstance(entry, dict):
                continue
            path = entry.get("path", "")
            if entry.get("type") not in ("blob", "file") or not path.endswith((".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".md", ".css", ".html")):
                continue
            try:
                validate_path(path)
            except ValueError:
                continue
            if any(x in path.lower() for x in ("vendor/", "dist/", "build/", "migrations/")):
                continue
            if entry.get("size", 0) is not None and entry.get("size", 0) > 45000:
                continue
            candidates.append(path)
        # Keep a bounded cross-stack candidate set rather than returning only the
        # alphabetically first backend files for a backend+frontend repository.
        if len(candidates) > limit:
            from collections import deque
            buckets: dict[str, deque[str]] = {}
            for path in candidates:
                head = path.split("/", 1)[0]
                buckets.setdefault(head, deque()).append(path)
            fair = []
            while len(fair) < limit and any(buckets.values()):
                for bucket in buckets.values():
                    if bucket and len(fair) < limit:
                        fair.append(bucket.popleft())
            return fair
        return candidates

    def read(self, repo: str, path: str, branch: str, max_bytes: int) -> str:
        owner, name = self.verify(repo)
        validate_path(path)
        validate_branch(branch)
        raw = self._call("get_file_contents", {"owner": owner, "repo": name, "path": path,
                          "ref": f"refs/heads/{branch}"})
        return _file_text(raw, path, max_bytes)

    def create_new_repository(self, *, owner: str, name: str, description: str = "",
                              private: bool = True, base_branch: str = "main") -> tuple[str, str]:
        """Explicit operator-only write, separate from agent PR publication.

        No retry: if GitHub creates a repository and the response is lost, the
        user must inspect GitHub and link it manually.
        """
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner) or not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
            raise GitHubMCPError("Invalid GitHub owner or repository name")
        validate_branch(base_branch)
        raw = self._call("create_repository", {"name": name, "description": description[:350],
                    "private": bool(private), "autoInit": True}, write=True)
        result = _parsed(raw)
        if isinstance(result, str):
            found = re.search(r"https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)", result)
            if found:
                result = {"full_name": f"{found.group(1)}/{found.group(2)}", "default_branch": base_branch}
        if not isinstance(result, dict):
            raise GitHubMCPError("Repository may have been created but its identity was not confirmed. Check GitHub manually; do not retry automatically")
        if isinstance(result.get("repository"), dict):
            result = result["repository"]
        full_name = result.get("full_name")
        if not isinstance(full_name, str):
            url = result.get("html_url")
            if isinstance(url, str) and url.startswith("https://github.com/"):
                full_name = url[len("https://github.com/"):].strip("/")
        if not isinstance(full_name, str) or full_name.lower() != f"{owner}/{name}".lower():
            raise GitHubMCPError("GitHub repository identity could not be verified after create. Inspect GitHub; do NOT retry automatically")
        branch = result.get("default_branch") or base_branch
        return full_name, validate_branch(branch)

    def create_pull_request(self, repo: str, job_id: str, title: str, edits: list[dict],
                            base_branch: str, *, original_files: dict[str, str] | None = None,
                            max_bytes: int = 45000) -> str:
        """Explicitly orchestrate only three write tools after approval and checks.

        A second read detects ordinary changes to source files after proposal;
        this is not a transactional guarantee if the base branch moves later.
        Failure can leave an agent-review branch. Do not retry write calls.
        """
        owner, name = self.verify(repo)
        validate_branch(base_branch)
        if not re.fullmatch(r"[0-9a-f]{32}", job_id):
            raise GitHubMCPError("Invalid job id for PR branch")
        if not edits or len(edits) > 6:
            raise GitHubMCPError("PR requires 1-6 reviewed file edits")
        files = []
        for edit in edits:
            path = validate_path(edit["path"])
            value = edit["content"]
            if not isinstance(value, str) or len(value.encode("utf-8")) > max_bytes:
                raise GitHubMCPError(f"Invalid proposed file size: {path}")
            if original_files is None or path not in original_files:
                raise GitHubMCPError("PR edits must target reviewed existing files")
            files.append({"path": path, "content": value})
        # Fail closed if the original source changed while awaiting human approval.
        for path in (item["path"] for item in files):
            if self.read(repo, path, base_branch, max_bytes) != original_files[path]:
                raise GitHubMCPError(f"Base branch changed since review: {path}; re-run the task")

        branch = f"agent-review/{job_id[:12]}"
        self._call("create_branch", {"owner": owner, "repo": name, "branch": branch,
                                  "from_branch": base_branch}, write=True)
        self._call("push_files", {"owner": owner, "repo": name, "branch": branch,
                               "files": files, "message": f"agent: {title[:65]}"}, write=True)
        raw = self._call("create_pull_request", {"owner": owner, "repo": name,
                         "title": f"[AI reviewed] {title[:105]}", "head": branch,
                         "base": base_branch, "draft": True,
                         "body": "AI-generated proposal; human-approved with checks. Manual review is required."}, write=True)
        return _pr_url(raw, repo)
