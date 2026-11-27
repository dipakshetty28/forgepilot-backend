# ForgePilot 2.0 — Project and agent API examples

Interactive OpenAPI reference: http://127.0.0.1:8000/docs

## Health / runtime

```bat
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/api/config
```

## List registered projects

```bat
curl http://127.0.0.1:8000/api/projects
```

In live mode, add `-H "X-App-Key: YOUR_APP_API_KEY"` (this is NOT your OpenAI token). You can also use the Access key button in the UI.

The initial project `dipakshetty28/Nexterview` has base branch `master`. A separate `demo/calculator` is used for offline smoke tests.

## Add a future project (requires operator auth + MCP token scope)

```bat
curl -X POST http://127.0.0.1:8000/api/projects ^
  -H "X-App-Key: YOUR_APP_API_KEY" ^
  -H "Content-Type: application/json" ^
  -d "{\"name\":\"Inventory API\",\"repo\":\"your-org/inventory-api\",\"base_branch\":\"main\",\"description\":\"Customer inventory service\"}"
```

This validates GitHub MCP read access to the selected base branch when `RUN_MODE=live`, then stores it. Do not add a repo whose access you have not authorized. The operator API key controls project registration in this single-user version.

## Create a NEW GitHub repository and save as a project

Requires `RUN_MODE=live`, the app operator key and GitHub MCP repository-creation authorization. Repo creation is a real GitHub write. It is **private by default**, separately confirmed by the UI, and should never be automatically retried after a partial failure.

```bat
curl -X POST http://127.0.0.1:8000/api/projects/new-repository ^
  -H "X-App-Key: YOUR_APP_API_KEY" ^
  -H "Content-Type: application/json" ^
  -d "{\"name\":\"My New Service\",\"repository_name\":\"my-new-service\",\"owner\":\"dipakshetty28\",\"private\":true,\"base_branch\":\"main\"}"
```

The owner must match `GITHUB_REPO_OWNER`. If GitHub creates the repository but ForgePilot cannot confirm the result, check GitHub first and use Add Existing; do not blindly retry.

## Browse source files for a selected project

```bat
curl -H "X-App-Key: YOUR_APP_API_KEY" ^
 "http://127.0.0.1:8000/api/github/files?project_id=YOUR_PROJECT_ID"
```

## Generate a proposed change (Nexterview)

```bat
curl -X POST http://127.0.0.1:8000/api/jobs ^
  -H "X-App-Key: YOUR_APP_API_KEY" ^
  -H "Content-Type: application/json" ^
  -d "{\"project_id\":\"YOUR_NEXTERVIEW_PROJECT_ID\",\"repo\":\"dipakshetty28/Nexterview\",\"title\":\"Harden endpoint error handling\",\"instruction\":\"Make one small improvement to an existing endpoint without changing authentication rules or API response schema. Explain verification steps.\",\"paths\":[\"backend/app/main.py\"],\"publish_pr\":false}"
```

`publish_pr=false` is the recommended first inspection run. Before approval, inspect the returned plan and `state.audit.diff` in the UI. After you trust the behavior, you can submit another task with `publish_pr=true`, and then explicitly approve it. Publication still depends on the configured Docker verification gate.

## Approve or reject

```bat
curl -X POST http://127.0.0.1:8000/api/jobs/YOUR_JOB_ID/approval ^
  -H "X-App-Key: YOUR_APP_API_KEY" ^
  -H "Content-Type: application/json" ^
  -d "{\"approved\":true}"
```

Use `false` to reject. This is a one-way human decision; you cannot approve a rejected job later.

## Delete a project (does not delete GitHub repository)

```bat
curl -X DELETE http://127.0.0.1:8000/api/projects/YOUR_PROJECT_ID ^
  -H "X-App-Key: YOUR_APP_API_KEY"
```

## Status codes

- `200` successful retrieval or decision
- `201` project or job created
- `400` invalid repo, invalid operation, or run failure
- `401` operator key missing/wrong
- `404` project/job missing
- `409` already registered or wrong job state
- `422` bad schema or live repo read probe failed
- `429` jobs cap reached

**Never put real secrets in committed scripts or terminal screenshots.**
