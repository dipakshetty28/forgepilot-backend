# MCP + LangGraph interview prep - questions with concise answers

1. **Why MCP?** Standard tool discovery/invocation interface across GitHub, Jira and future integrations. It is more valuable with multiple tool providers than with a single API.
2. **Why not use the GitHub REST API directly?** REST is perfectly valid and sometimes simpler. MCP separates tool server maintenance from agent orchestration and makes multi-tool expansion more consistent.
3. **Does MCP replace LangGraph?** No. LangGraph owns state transitions and approval. MCP is the protocol and tooling bridge to external services.
4. **What is the MCP host/client/server relationship?** ForgePilot's backend is the host, MultiServerMCPClient is the client, GitHub operates the remote MCP server, and GitHub itself stores repository contents.
5. **How is GitHub authenticated?** A fine-grained PAT in the backend's `.env` is sent as a bearer token to the official remote MCP server. Never to the model or browser.
6. **What transport does your adapter use?** Streamable HTTP via `transport="http"` with explicit headers.
7. **Which MCP read tools?** `get_repository_tree` and `get_file_contents` from the read-only endpoint.
8. **Which MCP write tools?** `create_branch`, `push_files`, and `create_pull_request` with `draft=true`.
9. **Can the LLM invoke arbitrary MCP tools?** No. A deterministic backend adapter holds the fixed allowed tool names and arguments.
10. **What happens before a GitHub write?** LangGraph review and human approval, sandbox test gate, then a fresh read to detect baseline changes.
11. **Why re-read source before publishing?** Prevent common stale-change overwrites when code changed during human review. Not a fully atomic concurrency check.
12. **Why separate read and write MCP connections?** Defense in depth: readonly endpoint, restrictive headers and local policy ensure an agent browsing code cannot accidentally mutate it.
13. **How do you avoid tool schema mismatches?** Tool discovery at runtime and explicit required-name checks; fail closed if expected tools are absent. Mock tests cover expected responses.
14. **What does `handle_tool_errors=False` do?** It raises an exception for MCP server tool errors rather than quietly treating error text as a successful tool output.
15. **How does LangGraph resume after approval?** `interrupt()` checkpoints a thread ID; an API approval calls `Command(resume={"approved":true})` on that same checkpoint.
16. **Why SQLite?** Simple local durability. Production scale needs Postgres, a queue and durable multi-worker checkpointing.
17. **How do you sandbox code?** Docker with no network, read-only root, non-root user and resource caps. It is not sufficient for arbitrary malicious code.
18. **How do you measure success?** Golden tasks, unit-test pass rate, source diff validity, PR acceptance rate, model cost, latency and tool failure rate.
19. **What failure if branch creation succeeds but PR fails?** Partial GitHub state. Do not blindly retry write operations; log and investigate the branch manually.
20. **Would you put this on Vercel?** The static UI can, but the complete local prototype relies on SQLite and Docker. Deploy the backend on a container host with durable storage; production needs separate isolated workers.
21. **How do you prevent prompt injection from repository files?** Treat files as data, never instructions, validate model-generated output and give the model no direct write tools. This reduces risk rather than eliminating it.
22. **What is the difference between demo and live mode?** Demo produces predefined sample changes and does not make MCP/LLM calls. Live mode uses the MCP server and model API with explicit credentials.

## 45-second truthful project explanation

"I built an AI software engineering assistant that can inspect a repository, propose a small code change, run it through review and testing, and prepare a draft PR. I used LangGraph for the workflow and approval checkpoint, while GitHub access goes through MCP using the official GitHub MCP server. I deliberately keep read operations separate from writes, and the agent can't publish changes just because the model asks it to: the backend checks the diff, waits for human approval, and checks test results first. I started with a direct REST approach, but switched to MCP so it would be easier to add other tools later. The demo runs offline; for live mode I use a fine-grained GitHub token and OpenAI API key."

**Use the final sentence accurately: the bundled project implements MCP in live mode, but you should only claim real remote GitHub usage in an interview after you personally run and verify it with your credentials and a disposable repository.**
