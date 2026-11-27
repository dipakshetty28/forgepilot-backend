# Implementation explained: how every major file works

## Why the integration changed

Earlier ForgePilot used `app/github_client.py` with `httpx` against `https://api.github.com`. That file has been **removed**. The updated version uses `app/github_mcp.py`: it discovers tools from GitHub's official MCP server and invokes them using LangChain's MCP adapter. The LLM does not choose arbitrary GitHub tools. Instead, the **backend** invokes a small known set at precise workflow stages.

## `app/github_mcp.py`

- `validate_branch()` restricts the configured base branch. Branch names such as `main` and `develop` work; unsafe expressions are rejected.
- `validate_mcp_url()` defaults to the official HTTPS endpoint; a custom server needs explicit `ALLOW_CUSTOM_MCP_SERVER=true` because it receives a GitHub token.
- `GitHubMCPClient.verify()` ensures requested repo is syntactically valid and present in `GITHUB_REPO_ALLOWLIST`.
- `_connection(write=False)` configures `/mcp/readonly`, `X-MCP-Readonly:true`, and read tool allowlist.
- `_connection(write=True)` configures the normal MCP endpoint with **only** `create_branch`, `push_files`, `create_pull_request` available.
- `_invoke_async()` creates `MultiServerMCPClient({"github": connection}, handle_tool_errors=False)`, loads tools and selects an exact name.
- `_call()` calls the async SDK from sync code via `asyncio.run()`. The backend uses normal sync FastAPI handlers, which run in worker threads.
- `_parsed()` and `_file_text()` normalize text and embedded-resource shapes, reject error blocks/binary, enforce byte limit.
- `list_paths()` uses `get_repository_tree` for a bounded set of code files, then the LLM selects paths only from that list.
- `read()` invokes `get_file_contents` with an explicit branch reference.
- `create_pull_request()` verifies file paths and byte sizes, re-reads baseline files, then calls `create_branch` → `push_files` → `create_pull_request(draft=true)`.

## `app/engine.py`

`AgentEngine.start()` obtains repo content, creates a SQLite job, invokes LangGraph until it reaches an approval checkpoint and returns a reviewable diff. `AgentEngine.resume()` resumes the same checkpoint after a validated boolean decision. Graph nodes are explicit: `_plan`, `_draft`, `_review`, `human_approval`, `_tests`, `_publish`.

**Important:** During plan/draft the LLM receives file content as untrusted context, **not** MCP tool credentials. All GitHub operations are deterministic backend calls. A job can still fail after branch creation, so logs show failure and operator cleanup is required.

## `app/llm.py`

Uses OpenAI Responses API structured parsing through Pydantic `LLMPlan` and `LLMChangeSet` schemas. LLM-produced paths and content are validated before acceptance. In demo mode output is a fixed example, not LLM-generated.

## `app/review.py`

Checks schema/path policy, blocks new or protected files and common dangerous additions, verifies Python syntax and produces a unified diff. This is a deterministic gate and cannot replace independent code review/security testing.

## `app/sandbox.py`

Creates a temporary source tree, applies proposed edits in it (not to local repo), discovers `test_*.py`, then optionally runs Python `unittest` inside Docker with no network, read-only root, dropped caps, CPU/memory/PID limits and non-root user. Without Docker it reports `executed=false`; live publishing is blocked by default. It does not install arbitrary project dependencies.

## `app/main.py` and `static/`

FastAPI serves the UI and endpoints: `/`, `/health`, `/api/config`, `/api/jobs`, `/api/jobs/{id}`, `/api/jobs/{id}/approval`, `/api/github/files`, `/api/mcp/tools`. Job API endpoints use the `X-App-Key` header when `APP_API_KEY` is configured. The UI stores the app access key in browser `sessionStorage` for one tab; do not use on a shared device.

## `app/store.py` and checkpoint SQLite

Job states, events and checkpointer data are stored separately under `DATA_DIR`. A single-process prototype is sufficient locally. Horizontal scale needs a centralized DB, queue/worker model and concurrency controls.

## Testing strategy

`tests/test_mcp.py`: known MCP output shapes, tool availability, read-only/write separation, allowlist, base branch, stale edit rejection, failure handling, draft PR args and no automatic write retry.
`tests/test_core.py`: task/path validation, review safety, demo run/resume/reject, approved PR tool ordering.
`tests/test_api.py`: FastAPI responses, demo run lifecycle, no secret disclosure.
`scripts/evaluate.py`: three deterministic golden tasks for end-to-end demo regression.
`scripts/check_mcp.py`: **read-only actual remote MCP** tool discovery, requires valid PAT. It is not a write test.

## What is and is not verified

The packaged tests exercise live MCP paths using **mocked tool responses**, to avoid manipulating any real repository. They verify orchestration and call contracts but cannot prove your GitHub PAT, network, organization permission, remote MCP toolset, or hosted production behavior will work. Use `scripts/check_mcp.py` followed by a disposable test repository for live verification. No real external PR was created as part of this build.
