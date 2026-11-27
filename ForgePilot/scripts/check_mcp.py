"""Read-only live connectivity check for the configured GitHub MCP repository.
Run from project root after filling .env: python -m scripts.check_mcp
NO branches, commits, or PRs are created.
"""
import sys
from app.config import Settings
from app.github_mcp import GitHubMCPClient, GitHubMCPError, READ_TOOLS


def main():
    settings = Settings()
    if not settings.github_token:
        print("GITHUB_TOKEN is empty. Set it in local .env; never paste it into chat.")
        return 2
    client = GitHubMCPClient(settings.github_token, settings.allowlist | {settings.initial_project_repo.lower()},
                            base_branch=settings.github_base_branch,
                            mcp_url=settings.github_mcp_url,
                            allow_custom_server=settings.allow_custom_mcp)
    print("[1/3] Connecting to GitHub MCP read-only endpoint...")
    try:
        tools = set(client.discover_read_tools())
        if not READ_TOOLS <= tools:
            print("Missing tools:", ", ".join(sorted(READ_TOOLS - tools)))
            return 1
        print("[2/3] Reading", settings.initial_project_repo, "branch", settings.github_base_branch)
        candidates = client.list_paths(settings.initial_project_repo, settings.github_base_branch, 12)
        if not candidates:
            print("No readable source candidates. Check the repository branch and PAT scope.")
            return 1
        print("Discovered files:", ", ".join(candidates[:8]))
        print("[3/3] Reading repository AGENTS.md over MCP...")
        instructions = client.read(settings.initial_project_repo, "AGENTS.md", settings.github_base_branch, 8000)
        print("Repo instructions loaded:", len(instructions.encode("utf-8")), "bytes")
    except Exception as exc:
        # Deliberately hide error body/URL so tokens cannot be echoed by mistake.
        print("MCP read check failed:", type(exc).__name__, "- verify token, branch and permissions")
        return 1
    print("PASS. MCP repository read is connected. NO GitHub writes occurred.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
