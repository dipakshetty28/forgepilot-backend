# ForgePilot 2.1 — GitHub MCP coding assistant

**Nexterview is the first configured real repository:** [`dipakshetty28/Nexterview`](https://github.com/dipakshetty28/Nexterview), base branch **`master`**. Add other repositories from the **Repositories** area of the browser UI. Each project has its own repo and branch, stored in SQLite; tasks, plans, proposals and draft PRs are tied to the selected project. You do NOT have to rewrite the application or `.env` for each future repo, as long as the GitHub token has permission.

> **Current validation status:** The demo and mocked API/MCP integrations are tested locally. The actual Nexterview repository was inspected using the connected GitHub account, including its `AGENTS.md`, README and file tree. No live OpenAI call or hosted GitHub MCP write has been executed without your personal application keys. A real PR requires you to configure those keys and approve the exact diff. Nothing is pushed automatically just by installing the app.

## 1. What it does

1. Select **Nexterview** or another saved project.
2. Enter a coding request; optionally choose a few real source files (backend or frontend).
3. ForgePilot uses **GitHub MCP read tools** to retrieve repository source and its `AGENTS.md` / README guidance. Repository content is treated as untrusted context, never executable instructions.
4. **OpenAI** selects relevant files (if none were specified), produces a structured plan and proposes conservative **whole-file replacements** using typed Pydantic output.
5. **LangGraph** records plan → code → static review → **durable human approval interrupt** → sandbox check → publish.
6. You review the diff and **approve or reject** it in the browser.
7. If `publish_pr` was explicitly selected and the configured validation gate passes, **GitHub MCP write tools** create a new `agent-review/*` branch, commit changes and open a **DRAFT** pull request. The application never merges PRs.
8. View status, warnings, checks and the PR URL in the job timeline. Run history and project registry are stored in SQLite.

### Architecture

```text
Browser (project selector / task / diff / approval)
    |
    v
FastAPI (X-App-Key; schema/path validation; project registry in SQLite)
    |
    v
LangGraph + SQLite checkpointer
    |
    +--> GitHub MCP (read-only) --> Nexterview or selected repo
    |      get_repository_tree / get_file_contents
    |
    +--> OpenAI Responses API --> plan + structured file replacements
    |
    +--> static review --> human approval interrupt
    |
    +--> isolated Docker checks (optional; disabled by default)
    |
    +--> GitHub MCP (write) --> create_branch / push_files / create_pull_request
    |
    v
Audit trail + draft PR link
```

MCP is the *tool interface*; LangGraph is the *workflow orchestrator*. Your ChatGPT GitHub connection is **not** automatically shared with this standalone app; ForgePilot uses its own `GITHUB_TOKEN` from your local environment.

### New in version 2.1: calmer, more practical interface

The **Overview** page is now a straightforward workspace with plain navigation, repository cards, a focused **New task** form, and an **Activity** list. The former diagram-heavy mission-control view is gone. The **Access key** button opens a masked dialog; it still stores the key only in your browser tab session. The PR checkbox clearly explains that leaving it unchecked means **no pull request**. Run details distinguish syntax-only checks from tests that actually executed. The MCP, LangGraph, approval and publishing backend is retained.

Actual screenshots: [Overview](docs/screenshots/overview.webp) · [New task](docs/screenshots/new-task.webp) · [Mobile](docs/screenshots/mobile.webp). See [UI notes](docs/UI_UPDATE.md).

## 2. Real Nexterview details (verified)

- Repo: `https://github.com/dipakshetty28/Nexterview`; default branch `master`.
- Backend: FastAPI, SQLAlchemy 2, Alembic, PostgreSQL, Redis; JWT authentication and role-based access control.
- Frontend: Next.js 15, React 19, TypeScript, Tailwind CSS.
- Real source paths include `backend/app/main.py`, `frontend/app/page.tsx`, and `frontend/app/layout.tsx`.
- `AGENTS.md` asks for production-grade changes, strict TypeScript, PostgreSQL (not SQLite **in the target repository**), no mock auth, security checks, API contracts and verification. ForgePilot reads this guidance for project context; its own small SQLite run database is separate from Nexterview's PostgreSQL.
- **Nexterview itself remains unchanged**. We have *not* pushed a branch or created a PR on it yet.

## 3. Prerequisites

| Item | Windows | Why |
|---|---|---|
| Python | Python 3.11, 3.12 (preferred), or 3.13; enable `py` launcher | FastAPI, LangGraph, OpenAI SDK, MCP adapter |
| VS Code | Install Python extension | Editing and running |
| Git | Git for Windows (optional for ForgePilot; useful for Nexterview) | Review code |
| Docker Desktop | Optional for sandbox checks | Executes generated code without host access |
| OpenAI API key | From OpenAI API project (not a ChatGPT subscription) | Real planning and coding |
| GitHub PAT | **Fine-grained** PAT with access to selected repositories | Official GitHub remote MCP server |

**Never send API keys in chat or commit `.env`.** Keep your API keys on your machine or in your hosting provider's secret storage. On public hosts, do not enable live mode without a strong `APP_API_KEY`, HTTPS and additional access controls. This is a **single-operator development tool**, not a multi-tenant production SaaS.

## 4. Installation — VS Code + Windows Command Prompt

```bat
REM 1. Download ZIP and extract it.
REM 2. Open the extracted forgepilot folder in VS Code.
REM 3. VS Code: Terminal > New Terminal > Command Prompt.
cd path\to\forgepilot

REM 4. Check Python is installed
py --version
py -0p

REM 5. Install dependencies (creates .venv)
scripts\install_windows.cmd

REM 6. Copy the example if needed; the ZIP has an empty-credentials safe .env
copy .env.example .env

REM 7. Start safe offline demo first
scripts\start_windows.cmd
```

**Windows note:** The installer now auto-detects Python 3.12, 3.11, or 3.13. If you have Python 3.11 installed, you do not need to install 3.12 just to run the demo. See `docs/WINDOWS_PYTHON_FIX.md` for troubleshooting.

Open **http://127.0.0.1:8000**. Choose **Offline Calculator Demo**, submit a task, inspect the diff, and approve. No OpenAI/GitHub credentials are required. The offline demo does not touch Nexterview.

### Linux / macOS / WSL

```bash
cd forgepilot
bash scripts/install_unix.sh
cp .env.example .env
source .venv/bin/activate
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

## 5. Activate real Nexterview + GitHub MCP

Open `.env` and set the values below. **Put real tokens only on your computer; not in ChatGPT or source control.**

```dotenv
RUN_MODE=live
OPENAI_API_KEY=YOUR_PRIVATE_API_KEY
OPENAI_MODEL=gpt-4o-mini
GITHUB_TOKEN=YOUR_PRIVATE_FINE_GRAINED_GITHUB_PAT
GITHUB_MCP_URL=https://api.githubcopilot.com/mcp/
GITHUB_BASE_BRANCH=master
GITHUB_REPO_ALLOWLIST=dipakshetty28/Nexterview
GITHUB_REPO_OWNER=dipakshetty28
INITIAL_PROJECT_REPO=dipakshetty28/Nexterview
INITIAL_PROJECT_NAME=Nexterview
APP_API_KEY=MAKE_A_RANDOM_STRING_AT_LEAST_24_CHARACTERS
ALLOW_DOCKER_EXECUTION=false
REQUIRE_DOCKER_FOR_PR=true
```

**Fine-grained GitHub PAT:** select repository `Nexterview` and grant **Contents: read/write, Pull requests: read/write, Metadata: read**. Other repos can be selected when you create a PAT or adjust its repository access; do not grant all repositories without a reason. For read-only inspection, narrower permissions are enough. Do not give admin permissions, Actions write, or organization-wide access unless a specific workflow needs them.

Verify credentials **from VS Code Command Prompt** while `.venv` is active:

```bat
.venv\Scripts\activate.bat
python -m scripts.check_mcp
python -m scripts.check_openai
scripts\start_windows.cmd
```

`check_mcp` performs read-only `get_repository_tree` and `get_file_contents` calls for Nexterview. `check_openai` makes one tiny real model request and may incur a small charge. Once the checks pass, click **Access key** in the ForgePilot header and enter the `APP_API_KEY` that you stored in `.env` (this is *not* the OpenAI key). Then select **Nexterview**.

## 6. Your first real coding task

Choose **Nexterview** (base `master`), check **Browse MCP files**, select an appropriate existing source file such as `backend/app/main.py` or `frontend/app/page.tsx`. Example task:

> Investigate and improve the error handling for one small existing endpoint without changing its response contract or authentication rules. Keep the change small, explain its risks, and outline verification steps.

Start with **"publish draft PR" unchecked**. The UI shows the plan, file replacements and unified diff. Confirm that the proposed code is correct before approving any testing or publishing. After successful dry review, create a new task with PR publishing checked if you want a real draft PR.

### IMPORTANT: Nexterview verification and Docker gate

The target repository uses **Next.js/TypeScript** and a **FastAPI/PostgreSQL** backend. Full regression suites require that project's dependencies, database and environment. ForgePilot's built-in Docker sandbox is intentionally minimal and **does not run Nexterview's full Compose/test suite**. With `REQUIRE_DOCKER_FOR_PR=true` (safe default), an unverified live PR is **blocked**.

You can choose a conscious *draft-review-only workflow* by setting `REQUIRE_DOCKER_FOR_PR=false`, restarting the app, reviewing the exact diff, and confirming the warning. This permits creating a **DRAFT PR even when integration tests did not execute**; it does **not** mean tests passed. Run Nexterview's own verification steps and GitHub Actions before merging. The app never merges PRs. For projects with supported Python unittest tests, you may enable `ALLOW_DOCKER_EXECUTION=true` and pre-pull `python:3.12-slim`, then run checks under Docker's network-off, non-root, read-only limits.

**When using ForgePilot in Docker Compose:** Docker-in-Docker is disabled intentionally. Do not mount the host Docker socket into a publicly accessible container. Running the app natively on a developer workstation is the simplest path for sandbox checks.

## 7. Add another project later

In the UI choose **Projects → Add another GitHub project**. Enter:

- Project name (e.g. "Inventory Service")
- GitHub repository slug (`owner/repo`)
- Base branch (`main`, `master`, `release/v2`, etc.)
- Description (optional)

ForgePilot validates the repo path and branch. In `RUN_MODE=live`, the authenticated operator triggers a **read-only GitHub MCP check** on that repo and branch before it is stored. If the PAT cannot read the new repo, the add operation fails with an error and does not authorize it. Your added projects persist in `data/jobs.sqlite3`. Existing projects, jobs, and runs remain separate by selected repo, but share one operator account and one app database.

To create a **brand-new GitHub repository** instead, check **Create a NEW GitHub repository** in the same form. Confirm the real GitHub write. It defaults to **private**; choose public only if you want that visibility. Creation uses the GitHub MCP `create_repository` tool with `autoInit`, then saves the created repository as a project. For now this works only under `GITHUB_REPO_OWNER=dipakshetty28` (set your own GitHub account name if different). Your GitHub PAT must have repository-creation privileges, which may differ from the fine-grained token permissions required to edit Nexterview. If creating a repository fails, check GitHub first; it might already exist due to a partially completed request. You can always create the repo on GitHub and use **Add existing** instead. No automatic retries are performed for GitHub writes.

**No new deploy/rebuild is required** to add a repo. You may need to expand the PAT's selected repository access. Use a token with least privilege, and rotate credentials if leaked. The `GITHUB_REPO_ALLOWLIST` entry authorizes the *bootstrapped* repo; subsequently added projects are explicitly approved by the authenticated operator and persisted.

## 8. Tests, smoke tests, and monitoring

```bat
.venv\Scripts\activate.bat
pytest -q
python -m scripts.evaluate
python -m compileall app scripts tests
```

API checks:

```bat
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/api/config
REM Live routes require: -H "X-App-Key: YOUR_APP_API_KEY"
```

UI has project selection, task creation, diff review, explicit approval, run history, source paths, and optional draft PR creation. Detailed examples are in `docs/API_EXAMPLES.md`.

## 9. Key code walkthrough

| File | Responsibility |
|---|---|
| `app/main.py` | FastAPI, authenticated project/task routes and status |
| `app/store.py` | Durable SQLite project registry, job history and timeline |
| `app/config.py` | Environment configuration and live-mode protection |
| `app/github_mcp.py` | Official GitHub MCP client, read/write allowlisting and PR publishing |
| `app/engine.py` | LangGraph plan → draft → review → interrupt → verify → publish |
| `app/llm.py` | OpenAI Responses API function calling and typed proposals |
| `app/review.py` | Static review, protected paths and human-visible unified diff |
| `app/sandbox.py` | Optional constrained Docker Python unittest sandbox |
| `static/` | Responsive single-operator UI |
| `tests/` | Mocked MCP, REST API, project registry and demo regression tests |

## 10. Troubleshooting

| Symptom | Cause and action |
|---|---|
| MCP missing tool | Ensure `GITHUB_MCP_URL` is official; run `python -m scripts.check_mcp`; check PAT selected repo and server tool support |
| 401 in UI | Enter your private `APP_API_KEY` via the UI's Access key dialog |
| No source files | Use existing paths from Browse MCP files; check correct repo's branch (Nexterview is **master**) |
| OpenAI error | Check model access, API credits and `OPENAI_API_KEY`; run `python -m scripts.check_openai` |
| PR doesn't appear | Enable "draft PR" before submitting; approve diff; inspect tests status; with default gate, Docker tests must have executed |
| PR prevented because no Docker tests | Use target repo's own CI; keep safe default or explicitly opt into draft-review-only mode as explained above |
| More repos unavailable | The PAT must allow the new repository; only an operator with `APP_API_KEY` can register it |
| Browser loads but run fails | Look at run events, then inspect FastAPI console logs; no secrets are sent to browser |

### Not included / security caveats

- This version does **not** provide individual user signup/login, organizations, tenant isolation, automatic merging, fully isolated multi-tenant build workers or a hosted key vault.
- The agent can propose replacements for **existing** safe files; it does not create/delete arbitrary files or modify test/CI/secret paths.
- For a publicly hosted live service, add proper identity, rate limiting, a queue, durable managed storage, network isolation, audit retention, and secret management before exposing it to others. SQLite on ephemeral hosts will not preserve jobs.
- **Integration honesty:** No real Nexterview write or external OpenAI model call has been performed in this packaged build. Those must be verified with your local keys, preferably on a disposable branch.

For architecture and a complete guided walkthrough, see `docs/ForgePilot_Nexterview_Project_Guide.pdf` and `docs/REAL_REPO_ARCHITECTURE.md`.


## Portfolio demo and access-key connection

The separate portfolio includes an offline interactive walkthrough and a connected API client. Read [docs/PORTFOLIO_CONNECTION.md](docs/PORTFOLIO_CONNECTION.md) before enabling access from the internet. Use `PORTFOLIO_ALLOWED_ORIGINS` to permit the exact portfolio browser origin for requests bearing `X-App-Key`. The backend MUST be live, protected, and reachable for connected mode.
