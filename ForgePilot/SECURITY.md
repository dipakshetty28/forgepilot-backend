# Security boundaries and deployment warnings

- Official GitHub MCP server is the default tool provider. The application does **not** call GitHub REST endpoints directly. `ALLOW_CUSTOM_MCP_SERVER=true` can redirect your GitHub PAT to a chosen HTTPS MCP server: do not enable unless the server is owned/trusted.
- Require exact `GITHUB_REPO_ALLOWLIST`. The app checks it before each read/write.
- Read only: `/mcp/readonly`, `X-MCP-Readonly:true`, and a local tool-name allowlist.
- Write: a separate tool-name allowlist that only permits `create_branch`, `push_files`, `create_pull_request` and is called after approval, test gate and source recheck.
- Model output and repository text are untrusted. The LLM receives no GitHub token or unrestricted MCP tool handle.
- GitHub PAT and OpenAI key are read from environment, never from browser. A public production service needs user auth beyond the sample `X-App-Key`, real rate limits, scopes, audits, and tenant separation.
- Never commit `.env`. The ZIP includes only blank values for convenience. Use a secret manager in deployment.
- No GitHub writes in `RUN_MODE=demo`; no real model calls. `RUN_MODE=live` requires explicit credentials and access key.
- Docker test runner should be considered best-effort isolation and **not** a security boundary for malicious arbitrary repositories. Running code is opt-in. Never mount Docker daemon socket into an internet-facing container.
- The adapter checks that original source files have not changed before publishing but cannot guarantee atomic branch consistency. No automatic retries on mutating tools; partial failure can leave an `agent-review/` branch.
- For internet-facing production: use private access, OIDC/RBAC, durable Postgres state, per-tenant GitHub App tokens, safe sandbox workers, retry/idempotency and policy hardening.
