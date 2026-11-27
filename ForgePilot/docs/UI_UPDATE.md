# ForgePilot 2.1 — Interface refresh

This update focuses on the working web interface. The goal was to make it look and read like a developer tool, not a marketing dashboard.

## What's different

- **Overview, Repositories, New task, Activity:** plain labels and no decorative architecture charts in the app UI. Detailed architecture documents remain in `docs/`.
- **Simpler project cards:** one click selects a saved repository; the selected branch remains visible. Nexterview defaults to `master` when configured.
- **Task form:** concise inputs, source file browsing, and a prominent opt-in checkbox for draft GitHub PRs. No checkbox = no PR.
- **Review screen:** existing plan, file changes, diff, approval, rejection, and export still work. The checks display now says explicitly when Docker tests did **not** run.
- **Access key:** `Access key` opens a masked, in-page dialog. The value is stored in `sessionStorage` for the tab, not embedded in website source or sent to the portfolio.
- **Mobile:** collapsible navigation and single-column forms.

## Screenshots

![Overview](screenshots/overview.webp)

![New task](screenshots/new-task.webp)

## Testing

The existing FastAPI, MCP, project registry and lifecycle tests still pass. Local browser QA also exercises the key dialog, repository form, PR checkbox, demo task creation, approval, test-status messaging, mobile navigation and horizontal overflow.

## What is not changed

- Real GitHub and OpenAI access still requires your credentials in `.env`.
- The demo is deterministic, not a live LLM.
- The Nexterview end-to-end MCP publish path is still **not verified with your credentials**.
- ForgePilot has a single-operator API-key model; do not make live mode publicly accessible.
- Docker test execution for a full Nexterview stack is not implemented; syntax-only checking is not a substitute for a proper test suite.
