# Portfolio ↔ ForgePilot (public demo + private connected workspace)

The portfolio at `https://dipak-shetty-portfolio.vercel.app/forgepilot/` has two modes.

1. **Demo (no key)**: a static, interactive and clearly labeled walkthrough. It does NOT call OpenAI, run a sandbox, authenticate to GitHub, or create a PR.
2. **Connect with access key**: a browser client that makes authenticated requests to a separately hosted ForgePilot FastAPI server. It supports connected projects, registering an existing repo, optional explicit creation of a **private** GitHub repo, browsing files, requesting a task, reviewing diffs, and approving/rejecting proposed changes. The real backend performs every operation.

**CRITICAL:** The portfolio alone cannot host a working live AI agent. A live, HTTPS accessible FastAPI backend with persistent storage and your OpenAI/GitHub MCP credentials is required. Its address is entered explicitly in the portfolio; access keys alone cannot connect to a nonexistent server. Do not paste your APP_API_KEY into ChatGPT or embed it in the portfolio source.

## Local two-terminal check

Start ForgePilot in one terminal:

```cmd
scripts\install_windows.cmd
scripts\start_windows.cmd
```

Serve the portfolio from its ZIP root in another terminal:

```cmd
py -3.11 -m http.server 8008
```

Visit `http://localhost:8008/forgepilot/`. The demo requires no configuration. To test connected mode, your ForgePilot server must be running in `RUN_MODE=live` with valid OpenAI, GitHub MCP and `APP_API_KEY` credentials; enter `http://localhost:8000` (loopback only) and the `APP_API_KEY` in the Connect tab. The browser makes preflight CORS requests from localhost:8008, so configure:

```env
PORTFOLIO_ALLOWED_ORIGINS=https://dipak-shetty-portfolio.vercel.app;http://localhost:8008
```

For another frontend domain, add that **exact** HTTPS origin to the semicolon-separated value. Restart the backend. HTTPS is necessary for public servers.

## Hosting the live backend

Deploy `ForgePilot` on a server or container hosting platform that supports persistent data storage and long-running Python processes; assign a protected HTTPS hostname, e.g. `https://forgepilot.example.com`. Set `RUN_MODE=live`, `APP_API_KEY` (24+ random characters), `OPENAI_API_KEY`, `GITHUB_TOKEN`, and an explicit `GITHUB_REPO_ALLOWLIST`. Use a persistent `DATA_DIR`, restrict ingress, and set `PORTFOLIO_ALLOWED_ORIGINS` to the portfolio hostname. The browser will verify live mode and challenge a protected endpoint before showing connected controls. It does not retain the access key in browser storage.

**Do not share the single workspace `APP_API_KEY` with untrusted visitors**. Everyone who knows it can see all registered projects and tasks and invoke server operations under the server's GitHub token. This app is **not a multi-tenant SaaS**; it has no separate user accounts, per-user repository permissions, or billing quotas. If you want to give strangers their own repos and agent runs, first implement user sign-in, per-user GitHub OAuth or installations, tenant-aware storage, quotas, rate limiting, budgets, audit logs, and isolated execution. Do not rely on `APP_API_KEY` as authorization for a public multi-user service.

Keep `REQUIRE_DOCKER_FOR_PR=true` unless you intentionally accept untested draft PRs. Docker execution is off by default; a separate isolated worker is required to safely run arbitrary repo test suites at scale. Do not expose your Docker socket from the public web container.

### API endpoints used by portfolio

- `GET /api/config` (public connection capability probe)
- `GET /api/projects` (authenticated)
- `POST /api/projects` (existing repository)
- `POST /api/projects/new-repository` (explicit GitHub write, confirmation required)
- `GET /api/github/files?project_id=...`
- `POST /api/jobs`
- `GET /api/jobs`, `GET /api/jobs/{id}`
- `POST /api/jobs/{id}/approval`

The portfolio intentionally never puts API keys in URLs, query strings, HTML, source code, or localStorage.
