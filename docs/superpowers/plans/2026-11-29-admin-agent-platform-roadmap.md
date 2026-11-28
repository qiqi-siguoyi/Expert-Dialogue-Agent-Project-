# XIAOWEI Admin and Agent Platform Roadmap

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement the roadmap task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver the approved XIAOWEI admin, identity, model, usage, memory, agent and MCP design as three sequential, independently testable implementation plans.

**Architecture:** Keep the existing Vue SPA and FastAPI modular monolith. Each phase adds one cohesive subsystem, its migrations, API, UI and tests without requiring a separate deployment.

**Tech Stack:** Vue 3, TypeScript, Pinia, FastAPI, SQLAlchemy 2, Alembic, MySQL 8, Redis 7, ARQ, Playwright, pytest.

**Spec:** `docs/superpowers/specs/2026-11-29-admin-and-agent-platform-design.md`

## Implementation Status

- [x] Phase 1 delivered: identity, approval, administrator management, audit and XIAOWEI visual foundation.
- [x] Phase 2 delivered: fixed `4.1flash`, encrypted credentials, Token quota, ledger, usage views and rolling memory.
- [x] Phase 3 delivered: Agent registry, assignments, Markdown skills, built-in tools, remote MCP and side-effect confirmation.
- [x] Backend and frontend verification passed on 2026-11-29.
- [x] MySQL migrations were validated from an empty temporary database through revision `0009_tool_invocations`.
- [x] Playwright passed 8 Chromium scenarios against the Compose stack.

## Global Constraints

- Product name is `XIAOWEI`; the system default Agent name is `琦琦`, which cannot be deleted or renamed.
- The frontend uses a fairy-tale grassland healing style in light and dark themes.
- The deployment is single-tenant with only `user` and `admin` roles.
- The model is fixed to `4.1flash`; there is no model selector.
- Each conversation has a lifetime cumulative Token limit of `500000` by default.
- All model calls, including regeneration, memory summary and tool loops, consume the conversation quota.
- Expert Agent configuration is not versioned and changes affect all future messages immediately.
- Skills are Markdown instructions only.
- MCP supports remote Streamable HTTP only.
- Side-effecting tools require explicit user confirmation.
- Preserve the existing user worktree changes. Start implementation only after those changes are owned and committed, or execute from a clean worktree that includes them.
- Every production behavior starts with a failing test, reaches a green test cycle, and ends with a focused commit.

## Delivery Order

### Phase 1: Identity, Admin Foundation and Visual System

Plan: `docs/superpowers/plans/2026-11-29-admin-identity-foundation.md`

Deliverable:

- User role/status state machine.
- Safe administrator bootstrap.
- Registration approval, rejection, resubmission, ban and enable.
- Administrator API authorization and audit log.
- XIAOWEI brand and grassland visual foundation.
- `/admin` shell and user management pages.

Exit gate:

- An administrator can approve a user, reject and reopen a submission, disable and enable an account.
- Pending, rejected and disabled users cannot access business APIs.
- `pytest backend/tests/test_user_status.py backend/tests/test_admin_users.py -v` passes.
- `npm test --prefix frontend` and `npm run build --prefix frontend` pass.

### Phase 2: Model Gateway, Token Ledger and Conversation Memory

Plan: `docs/superpowers/plans/2026-11-29-model-usage-memory.md`

Depends on: Phase 1.

Deliverable:

- Encrypted model credentials and fixed `4.1flash` gateway.
- Conversation token quota with reservation and reconciliation.
- Immutable token usage ledger and admin monitoring.
- Rolling summary plus recent full turns.
- Model, settings and usage admin pages.

Exit gate:

- `pytest backend/tests/test_token_quota.py backend/tests/test_memory.py backend/tests/test_model_gateway.py -v` passes.
- A conversation cannot make a model call beyond `used + reserved + next reservation`.
- A long conversation produces a summary while retaining recent turns.
- Usage is visible by user, Agent, purpose and time.

### Phase 3: Agent Registry, Tools, Skills and MCP

Plan: `docs/superpowers/plans/2026-11-29-agent-tools-mcp.md`

Depends on: Phases 1 and 2.

Deliverable:

- Default Agent `琦琦` and expert Agent registry.
- User assignment and new-conversation Agent selection.
- Markdown skills with lazy loading.
- Built-in tool loop.
- Streamable HTTP MCP discovery and invocation.
- Side-effect confirmation.
- Agent, tool, skill and MCP admin pages.

Exit gate:

- Every active user can use `琦琦`.
- A user only sees assigned expert Agents.
- Agent changes affect all future messages immediately.
- Read-only MCP tools execute automatically; side-effecting tools pause for confirmation.
- The full Playwright suite in the three plans passes.

## Cross-Plan Verification

- [x] **Run backend tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests -v`

Expected: all tests pass.

- [x] **Run frontend unit tests**

Run: `npm test --prefix frontend`

Expected: all Vitest suites pass.

- [x] **Run frontend typecheck**

Run: `npm run typecheck --prefix frontend`

Expected: exit code 0.

- [x] **Run frontend production build**

Run: `npm run build --prefix frontend`

Expected: Vite build succeeds.

- [x] **Validate Compose**

Run: `docker compose config --quiet`

Expected: exit code 0.

- [x] **Run end-to-end tests**

Run:

```powershell
$env:DEEPSEEK_MOCK = "true"
npm run test:e2e --prefix frontend
```

Expected: all Chromium scenarios pass.
