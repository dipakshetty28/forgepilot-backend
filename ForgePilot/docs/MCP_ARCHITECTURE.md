# ForgePilot MCP architecture and design decisions

## Architecture overview

```mermaid
flowchart TD
    U[Browser UI] --> A[FastAPI REST and access key]
    A --> H[(SQLite run history)]
    A --> G[LangGraph StateGraph]
    G --> C[(SQLite checkpoints)]
    G --> O[OpenAI structured planning + code edits]
    G -->|Read repository| M[GitHub MCP adapter]
    M -->|read-only MCP connection| R[Official GitHub MCP server /readonly]
    R --> GH[(GitHub repository)]
    G --> D[Deterministic diff and static review]
    D --> I{Human approval interrupt}
    I -->|Rejected| X[Stop: no execution or writes]
    I -->|Approved| S[Optional Docker sandbox]
    S -->|Checks failed| F[Stop: block publish]
    S -->|Checks passed and publish requested| P[Publish node]
    P -->|Recheck base files| M
    M -->|Controlled write MCP connection| W[Official GitHub MCP server]
    W -->|create_branch / push_files / create_pull_request| GH
    G -.-> T[OpenTelemetry / optional Langfuse]
```

## Trust zones and phases

| Phase | Trust level | Who chooses operations | MCP connection |
|---|---|---|---|
| User task validation | API-authenticated user input | Pydantic/backend | None |
| Repository discovery | GitHub repo may be adversarial | Backend `GitHubMCPClient.list_paths/read` | Read only |
| LLM planning and code proposal | Model results are untrusted | OpenAI structured schema + backend review | None |
| Human diff review | Human decision persisted | LangGraph `interrupt` and `Command(resume=...)` | None |
| Sandbox tests | Generated code risky | Backend-controlled restricted Docker invocation | None |
| Publish draft PR | Mutates repository | Backend, never raw model tool dispatch | Write tools only |

## Sequence diagram: read path

```mermaid
sequenceDiagram
    actor User
    participant API as FastAPI
    participant Engine as LangGraph / AgentEngine
    participant Adapter as GitHubMCPClient
    participant MCP as GitHub MCP readonly
    participant GitHub as GitHub repo
    participant LLM as OpenAI
    User->>API: POST /api/jobs (task, allowlisted repo, paths)
    API->>Engine: start(task)
    Engine->>Adapter: verify(repo), default_branch (configured)
    Engine->>Adapter: list_paths / read
    Adapter->>MCP: get_repository_tree / get_file_contents
    MCP->>GitHub: read-only data access
    GitHub-->>MCP: files and metadata
    MCP-->>Adapter: MCP tool results
    Adapter-->>Engine: bounded UTF-8 source files
    Engine->>LLM: structured plan and edits
    LLM-->>Engine: Plan / ChangeSet
    Engine->>Engine: static diff + policy review
    Engine-->>API: checkpoint waiting approval
    API-->>User: plan, diff, approve/reject
```

## Sequence diagram: write path

```mermaid
sequenceDiagram
    actor Reviewer
    participant API as FastAPI
    participant G as LangGraph
    participant S as Docker sandbox
    participant A as GitHubMCPClient
    participant R as GitHub MCP readonly
    participant W as GitHub MCP write
    Reviewer->>API: POST /approval approved=true
    API->>G: Command(resume)
    G->>S: run tests in container (if enabled)
    S-->>G: executed, passed, logs
    alt tests required and not executed/passed
        G-->>Reviewer: blocked - no GitHub write
    else actual tests passed and publish selected
        G->>A: publish reviewed edits
        A->>R: get_file_contents original paths again
        R-->>A: latest contents
        alt files changed since approval
            A-->>G: abort stale review
        else unchanged
            A->>W: create_branch
            A->>W: push_files
            A->>W: create_pull_request (draft=true)
            W-->>A: PR URL
            A-->>G: PR URL
        end
    end
```

## Exactly which GitHub tools are used?

Read-only MCP connection to `https://api.githubcopilot.com/mcp/readonly`:
- `get_repository_tree(owner, repo, tree_sha, recursive=true)` - select a bounded set of candidate paths.
- `get_file_contents(owner, repo, path, ref='refs/heads/<branch>')` - read existing source, reject binary/oversized files.

Controlled write MCP connection to `https://api.githubcopilot.com/mcp/`:
- `create_branch(owner, repo, branch='agent-review/<job-id>', from_branch=<configured base>)`.
- `push_files(owner, repo, branch, files=[{path,content}], message)` - one batch commit.
- `create_pull_request(owner, repo, title, head, base, body, draft=true)`.

Both connections use `Authorization: Bearer <token>`, restricted `X-MCP-Tools` and `X-MCP-Toolsets`. Read is also limited by `X-MCP-Readonly: true`. The application never exposes arbitrary MCP tools to the LLM. The remote server implements the GitHub interaction; ForgePilot no longer sends GitHub REST requests itself.

## LangGraph state and control flow

`AgentState` carries job id, task instruction, repo, base branch, source files, plan, edits, audit, decision, checks, result and PR URL. State is checkpointed in SQLite by `thread_id`.

1. `plan` - structured plan from OpenAI or deterministic demo.
2. `draft` - whole-file replacements for a subset of source paths.
3. `review` - Pydantic validation, changed-file checks, risky pattern screening, AST validation, unified diff.
4. `human_approval` - `interrupt()` returns checkpointed question to UI.
5. `run_tests` - Docker when explicitly enabled, otherwise syntax-only result labelled `executed=false`.
6. `publish` - called only with approval, passed checks and publish flag; write adapter re-reads original file content before mutating GitHub.

`RUN_MODE=demo` uses local sample files and a fixed patch; it never establishes a remote MCP session. `RUN_MODE=live` requires a valid OpenAI key, GitHub PAT, a repository allowlist, an application API key, and full LangGraph dependencies.

## Threats and mitigations

| Threat | Current mitigation | Remaining gap |
|---|---|---|
| Prompt injection in README/repo files | Source treated as data; backend chooses tool names | Not a proof against every prompt injection |
| Tool misuse | Server `readonly` and local tool names allowlist; write path only after approval/test | Privileged token still carries risk; scope carefully |
| Cross-repository reads | `GITHUB_REPO_ALLOWLIST` check | No enterprise tenant isolation |
| Credential theft via custom endpoint | Default official HTTPS URL; custom server requires opt-in | Host compromise and supply-chain risks remain |
| Path traversal/editing CI or secrets | `validate_path`, extension/directory checks | Not a complete content policy engine |
| Approval replay / stale changes | LangGraph checkpoint + status check + source re-read | Not fully transactional with GitHub branch movement |
| Sandbox escape | No network, caps and nonroot Docker | Docker not a strong hostile-code isolation boundary |
| Duplicate PR on tool failure | No automatic write retries | Manual partial-branch cleanup may be needed |
| Multi-user races | Single process and SQLite transactions | Requires durable queue/Postgres and idempotency for scale |

## MCP vs REST tradeoff

MCP standardizes the client/tool contract and server discovery. It does not remove the need for authentication, validation, version handling or approval. For a small GitHub-only app, direct REST can be simpler; MCP is useful when expanding to Jira, docs, CI and more systems through multiple MCP servers. Neither protocol inherently improves agent correctness.

## Further reading
- https://github.com/github/github-mcp-server/blob/main/docs/remote-server.md
- https://github.com/langchain-ai/langchain-mcp-adapters
- https://modelcontextprotocol.io/introduction

## High-resolution diagrams for zooming or presentations

- [Architecture overview image](figures/architecture_overview.png)
- [MCP read/write trust zones](figures/mcp_trust_zones.png)
- [LangGraph execution workflow](figures/workflow.png)

These PNG diagrams are also embedded in the editable DOCX and PDF architecture guides.
