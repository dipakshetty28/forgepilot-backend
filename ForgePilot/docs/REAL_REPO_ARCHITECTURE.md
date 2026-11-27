# ForgePilot — Multi-project, real GitHub MCP architecture

## Core design

- The operator has one local access key; each **project** stores display name, repository and base branch in SQLite.
- Authenticated project registration verifies MCP read permission before authorization; there is no arbitrary repository injection from the task prompt.
- A separate, opt-in **Create new repository** action uses MCP `create_repository` and requires operator confirmation; private by default. Repository creation is never a free-form LLM action. Partially completed writes must not be auto-retried.
- A task is bound to its project before any MCP call. LangGraph state retains `repo`, `branch`, `project_id`, source snapshot, diff and decision.
- MCP reads are performed with `X-MCP-Readonly: true` and restricted tool names. Write tools exist in a separate MCP configuration and are called only by the application, after checks and human approval.
- The model sees file contents and project guidance but never raw GitHub/OpenAI credentials. The model cannot invoke arbitrary MCP tools directly.
- GitHub MCP `get_repository_tree` selects bounded source candidates, `get_file_contents` reads full paths, and `create_branch`, `push_files`, `create_pull_request` publish an approved draft.
- Before writing, the adapter re-reads every proposed source to detect changed contents; a mismatch blocks the proposal. The branch can still move between operations, so this is not an atomic transaction.

## Sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as ForgePilot UI
    participant API as FastAPI
    participant DB as SQLite
    participant Graph as LangGraph
    participant MCP as GitHub MCP
    participant LLM as OpenAI
    User->>UI: Select project and coding task
    UI->>API: POST /api/jobs (project_id, instruction)
    API->>DB: Resolve trusted project + branch
    API->>MCP: Read tree, source and repo guidance (readonly)
    API->>Graph: Create run with checkpoint
    Graph->>LLM: Select files / plan / draft
    LLM-->>Graph: Typed plan and file replacements
    Graph->>Graph: Static review and diff
    Graph-->>UI: Human approval interrupt
    User->>UI: Approve exact diff
    UI->>Graph: Resume approved
    Graph->>Graph: Optional isolated tests
    alt draft PR requested and gate passed
      Graph->>MCP: Re-read source, create branch/push files/create DRAFT PR
      MCP-->>UI: Draft PR URL
    else tests incomplete or publish not chosen
      Graph-->>UI: Completed or tests_failed with honest status
    end
```

## Nexterview project

- **Repository:** `dipakshetty28/Nexterview`, **branch:** `master`
- **Backend:** FastAPI, SQLAlchemy, Alembic, PostgreSQL, Redis
- **Frontend:** Next.js 15, TypeScript, React 19, Tailwind
- **Repository instructions:** AGENTS.md forbids mock authentication/SQLite in Nexterview, requires strict TypeScript and tests/verification.
- This is ForgePilot's selected *target*, not part of ForgePilot's own application code.

## Threat model and constraints

- A repository README or source file may contain adversarial prompt-injection text; model output is treated as untrusted and must pass path and content checks.
- Operator must review the exact diff. Write MCP tools are not exposed to the LLM as a free-form agent toolset.
- PAT should use fine-grained repository permission, expiration and least privilege. Do not put tokens in prompts, GitHub commits, screenshots or PDFs.
- Docker only executes selected source files and Python unittest tests in a network-disabled, low-resource environment; it does not replicate Nexterview's full Postgres/Next.js integration tests.
- Default `REQUIRE_DOCKER_FOR_PR=true` stops unverified PR publishing. With explicit opt-out, a **draft PR** may be created after human approval without pretending tests ran. Always run Nexterview CI before merging.
- GitHub MCP mutations can partially succeed (branch created but PR failed); the client does **not** automatically replay writes. Inspect the branch before retrying.
- A user adding another project requires operator authorization and GitHub MCP read permission. This app is single-operator and not multi-tenant.

## API endpoints

| Method | Path | Notes |
|---|---|---|
| GET | `/health` | Unauthenticated liveness |
| GET | `/api/config` | Public-safe capability summary |
| GET | `/api/projects` | All registered projects; APP_API_KEY required in live mode |
| POST | `/api/projects` | Register existing project and MCP read probe in live mode |
| POST | `/api/projects/new-repository` | Explicitly create new private/public GitHub repo via MCP and register it |
| DELETE | `/api/projects/{id}` | Delete project registry entry; run history persists |
| GET | `/api/github/files?project_id={id}` | MCP tree file browsing |
| POST | `/api/jobs` | Start planning/diff generation; `project_id` bound |
| POST | `/api/jobs/{id}/approval` | Resume approved/rejected LangGraph checkpoint |
| GET | `/api/jobs/{id}` | Full run state and events |
| GET | `/api/mcp/tools` | Read-only tool probe |

See README for commands, `.env`, troubleshooting and security limitations.
