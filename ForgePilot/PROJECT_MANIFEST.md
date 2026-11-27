# ForgePilot 2.0 — Nexterview + reusable multi-project MCP edition

This is the updated **multi-project** version of the previous ForgePilot MCP ZIP. It is not a Nexterview code fork or a change to the existing Nexterview repository.

## What changed

- Pre-registered `dipakshetty28/Nexterview` using the verified default branch `master`.
- Persistent project registry (`projects` table) for name, `owner/repo`, base branch and description.
- Responsive UI for adding existing projects **or creating new private/public repositories through GitHub MCP**, selecting active project and browsing source files.
- API endpoints for listing, creating, deleting projects and browsing source candidates by `project_id`.
- Server-side task/project binding prevents using a different repo than the selected saved project.
- GitHub remote MCP probes existing project access before authorizing new live registrations; creating new repos uses a separate explicitly-confirmed write tool.
- Source selection now supports `.tsx` and `.jsx`, with bounded cross-directory candidate sampling.
- LangGraph run state includes project ID, branch and optional AGENTS.md/README reference guidance.
- Tests under nested `tests/` directories cannot be changed by the coding agent.
- The previous direct GitHub REST client remains absent; all actual app GitHub interactions are via MCP.

## Contents

- Source: `app/*.py`, `static/*`
- Windows setup: `scripts/install_windows.cmd`, `scripts/start_windows.cmd`
- Linux/macOS: `scripts/install_unix.sh`
- Credentials checks: `scripts/check_mcp.py`, `scripts/check_openai.py`
- Offline golden evaluations: `scripts/evaluate.py`
- Tests: `tests/test_api.py`, `tests/test_core.py`, `tests/test_mcp.py`, `tests/test_projects.py`
- Docs: `README.md`, `docs/API_EXAMPLES.md`, `docs/REAL_REPO_ARCHITECTURE.md`, `docs/ForgePilot_Nexterview_Project_Guide.docx/.pdf`
- Docker/hosting scaffolding: `Dockerfile`, `docker-compose.yml`, `render.yaml`
- Secrets: `.env.example` plus blank-credentials safe `.env`; no real tokens included.

## Verification as packaged

- 41 no-network pytest cases passed.
- 3/3 deterministic golden evaluations passed.
- FastAPI endpoints tested with TestClient; repository schema and branch guards tested.
- Existing Nexterview GitHub repository metadata and AGENTS.md were read through user's GitHub connector (NOT the standalone application's MCP token).
- Live OpenAI responses and GitHub MCP writes NOT tested without user-supplied local credentials; nothing pushed to Nexterview.

See README and the new Project Guide for exact steps, known test-gate limitation and security rationale.

## 2.1 UI refresh (November 2026)
- Simplified workspace UI and responsive CSS; no changes to MCP provider behavior.
- Masked access-key dialog instead of a browser prompt.
- Clearer distinction between syntax checks, unit tests and PR publication.
- Reference screenshots in `docs/screenshots/`.
