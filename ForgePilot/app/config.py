"""Environment configuration with explicit protection for live mode."""
from __future__ import annotations
import os
from pathlib import Path
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


def flag(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).lower() in ("1", "true", "yes", "on")


@dataclass(frozen=True)
class Settings:
    mode: str = os.getenv("RUN_MODE", "demo").lower()
    openai_key: str = os.getenv("OPENAI_API_KEY", "")
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    github_token: str = os.getenv("GITHUB_TOKEN", "")
    github_mcp_url: str = os.getenv("GITHUB_MCP_URL", "https://api.githubcopilot.com/mcp/")
    github_base_branch: str = os.getenv("GITHUB_BASE_BRANCH", "master")
    github_repo_owner: str = os.getenv("GITHUB_REPO_OWNER", "dipakshetty28")
    initial_project_repo: str = os.getenv("INITIAL_PROJECT_REPO", "dipakshetty28/Nexterview")
    initial_project_name: str = os.getenv("INITIAL_PROJECT_NAME", "Nexterview")
    initial_project_description: str = os.getenv("INITIAL_PROJECT_DESCRIPTION", "AI-native interview platform: FastAPI/PostgreSQL + Next.js/TypeScript")
    allow_custom_mcp: bool = flag("ALLOW_CUSTOM_MCP_SERVER", False)
    github_allowlist_raw: str = os.getenv("GITHUB_REPO_ALLOWLIST", "")
    app_api_key: str = os.getenv("APP_API_KEY", "")
    portfolio_allowed_origins_raw: str = os.getenv("PORTFOLIO_ALLOWED_ORIGINS", "")
    data_dir: Path = Path(os.getenv("DATA_DIR", "./data")).resolve()
    max_source_files: int = int(os.getenv("MAX_SOURCE_FILES", "6"))
    max_file_bytes: int = int(os.getenv("MAX_FILE_BYTES", "45000"))
    allow_docker: bool = flag("ALLOW_DOCKER_EXECUTION", False)
    docker_timeout: int = int(os.getenv("DOCKER_TIMEOUT_SECONDS", "40"))
    require_docker_for_pr: bool = flag("REQUIRE_DOCKER_FOR_PR", True)
    otel_console_exporter: bool = flag("OTEL_CONSOLE_EXPORTER", False)

    @property
    def portfolio_allowed_origins(self) -> list[str]:
        """Explicit browser origins permitted to call this server; never wildcard with an API key."""
        from urllib.parse import urlparse
        items = [x.strip().rstrip("/") for x in self.portfolio_allowed_origins_raw.split(";") if x.strip()]
        for origin in items:
            u = urlparse(origin)
            if (not u.scheme or not u.hostname or u.username or u.password or u.path or u.query or u.fragment or
                (u.scheme != "https" and not (u.scheme == "http" and u.hostname in ("localhost", "127.0.0.1")))):
                raise ValueError("PORTFOLIO_ALLOWED_ORIGINS must be HTTPS origins or local HTTP origins without paths")
        if "*" in items:
            raise ValueError("Wildcard CORS origins are forbidden for authenticated ForgePilot")
        return items

    @property
    def allowlist(self) -> set[str]:
        return {item.strip().lower() for item in self.github_allowlist_raw.split(";") if item.strip()}

    def validate(self) -> None:
        _ = self.portfolio_allowed_origins
        if self.mode not in ("demo", "live"):
            raise ValueError("RUN_MODE must be demo or live")
        if self.mode == "live":
            if not self.openai_key or not self.github_token or not self.allowlist:
                raise ValueError("Live mode requires OPENAI_API_KEY, GITHUB_TOKEN and GITHUB_REPO_ALLOWLIST")
            if len(self.app_api_key) < 24:
                raise ValueError("Live mode requires a strong APP_API_KEY (24+ characters)")
        from app.github_mcp import validate_branch, validate_mcp_url
        validate_branch(self.github_base_branch)
        from app.schemas import NewTask
        NewTask.repo_format(self.initial_project_repo)
        if not __import__("re").fullmatch(r"[A-Za-z0-9_.-]+", self.github_repo_owner):
            raise ValueError("GITHUB_REPO_OWNER is invalid")
        validate_mcp_url(self.github_mcp_url, self.allow_custom_mcp)
        if self.max_source_files < 1 or self.max_source_files > 15:
            raise ValueError("MAX_SOURCE_FILES must be between 1 and 15")
        self.data_dir.mkdir(parents=True, exist_ok=True)
