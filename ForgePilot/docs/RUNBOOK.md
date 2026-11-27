# Local runbook: Windows CMD, VS Code, MCP, testing and hosting

## Absolute beginner sequence

1. Install Python 3.12, VS Code and Python extension.
2. Extract ZIP and open `AI_Software_Engineering_Agent_Platform` in VS Code.
3. Select Terminal → New Terminal → Command Prompt.
4. Run:

```cmd
py -3.12 -m venv .venv
.venv\Scripts\activate.bat
python -m pip install -r requirements.txt
copy .env.example .env
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

5. Open http://127.0.0.1:8000. Do demo task. No credentials needed.
6. Use `Ctrl+C` to stop. Restart later with `.venv\Scripts\activate.bat` and `python -m uvicorn app.main:app --reload`.

### Verify Python and dependency installation

```cmd
py -3.12 --version
python -c "import fastapi,langgraph,langchain_mcp_adapters; print('MCP and LangGraph installed')"
python -m pytest -q tests
python scripts\evaluate.py
```

### Enable GitHub MCP live mode

In `.env`, set `RUN_MODE=live`, valid `OPENAI_API_KEY`, `GITHUB_TOKEN`, `GITHUB_REPO_ALLOWLIST`, a long `APP_API_KEY`, and `GITHUB_BASE_BRANCH` equal to your test repository's actual branch. Do **not** paste credentials into chat or docs.

```cmd
python -m scripts.check_mcp
python -m uvicorn app.main:app --reload
```

The connectivity check is read-only. In the UI enter APP_API_KEY and specify `owner/repo` and existing paths.

### Allow test and draft PR creation on disposable GitHub repo

Enable Docker Desktop and pre-pull image:

```cmd
docker version
docker pull python:3.12-slim
```

Then set `.env`: `ALLOW_DOCKER_EXECUTION=true`, keep `REQUIRE_DOCKER_FOR_PR=true`. Restart FastAPI, select source files **including** a real Python `tests/test_*.py` file, choose `Publish draft PR`, create task, review exact diff, approve. Only successful executed Docker tests permit MCP write operations. The draft PR must be reviewed manually.

### PowerShell alternative

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --reload
```

PowerShell execution policy: `Set-ExecutionPolicy -ExecutionPolicy Bypass -Scope Process`, then activate again.

### Docker Compose demo

```cmd
docker compose up --build
```

Go to http://localhost:8000. Compose intentionally **does not expose Docker daemon socket**. Remote hosting should use demo mode unless you provide secure testing workers.

### Important environment variables

| Name | Demo | Live |
|---|---|---|
| `RUN_MODE` | `demo` | `live` |
| `OPENAI_API_KEY` | blank | OpenAI key |
| `GITHUB_TOKEN` | blank | GitHub fine-grained PAT |
| `GITHUB_MCP_URL` | Official URL | Official URL |
| `GITHUB_BASE_BRANCH` | `main` | Actual repo branch |
| `GITHUB_REPO_ALLOWLIST` | blank | Exact repository owner/name |
| `APP_API_KEY` | blank | Long random app access key |
| `ALLOW_DOCKER_EXECUTION` | false | true only locally if trusted |
| `REQUIRE_DOCKER_FOR_PR` | true | keep true |
| `LANGFUSE_PUBLIC_KEY`/`LANGFUSE_SECRET_KEY` | blank | optional |

The complete list is in README and `.env.example`.

### Common failures

- Python not found: use `py -3.12` and install launcher.
- `ModuleNotFoundError`: activate `.venv` and reinstall `requirements.txt`.
- Error 401: set APP_API_KEY in the browser's key control.
- MCP connection failed: check token, network, org authorizations and current tool names.
- Repository not allowlisted: set `GITHUB_REPO_ALLOWLIST` and restart.
- `get_repository_tree` unavailable: remote toolset has changed; check official GitHub docs and probe.
- `Base branch changed since review`: re-run task; no write attempted.
- No sandbox execution: install Docker, set `ALLOW_DOCKER_EXECUTION=true`, include tests.
- Branch without PR after failure: inspect and delete leftover `agent-review/` branch manually.

### Related docs

`MCP_ARCHITECTURE.md`, `IMPLEMENTATION_EXPLAINED.md`, `INTERVIEW_PREP.md`, `.env.example`, `SECURITY.md`, plus the two illustrated guide documents and PDFs.
