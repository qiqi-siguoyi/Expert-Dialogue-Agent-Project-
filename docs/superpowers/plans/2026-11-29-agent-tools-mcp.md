# XIAOWEI Agent, Tools, Skills and MCP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the default Agent `琦琦`, assignable expert Agents, Markdown skills, built-in tools, remote Streamable HTTP MCP tools and side-effect confirmation to the XIAOWEI chat product.

**Architecture:** Store Agent and resource configuration in MySQL, resolve one accessible Agent when a conversation is created, and snapshot its configuration per message request. A server-controlled runtime loop executes only bound tools, while Redis coordinates side-effect confirmation.

**Tech Stack:** FastAPI, SQLAlchemy 2, Alembic, Redis, ARQ, MCP Python SDK, httpx, Vue 3, Pinia, Playwright.

**Spec:** `docs/superpowers/specs/2026-11-29-admin-and-agent-platform-design.md`

## Global Constraints

- The default Agent name is `琦琦`; it cannot be deleted or renamed.
- Expert Agents have no version history; edits affect all future messages immediately.
- Users choose an accessible Agent only when creating a conversation.
- `conversation.agent_id` is immutable after creation.
- Skills are Markdown instructions only and load through `load_skill`.
- Tools come only from built-in code and discovered MCP tools.
- MCP supports remote Streamable HTTP only.
- Unknown-risk MCP tools default to `side_effecting`.
- Maximum tool rounds are 6 by default and 12 at the hard ceiling.
- Tool results are capped at 16000 characters.
- Side-effect confirmations expire after 5 minutes.

## File Structure

**Backend create**

- `backend/app/models/agent.py`
- `backend/app/models/agent_resources.py`
- `backend/app/models/tool_invocation.py`
- `backend/app/services/agent_registry.py`
- `backend/app/services/agent_runtime.py`
- `backend/app/services/tool_registry.py`
- `backend/app/services/mcp_gateway.py`
- `backend/app/schemas/agent.py`
- `backend/app/schemas/agent_admin.py`
- `backend/app/api/admin_agents.py`
- `backend/app/api/admin_resources.py`
- `backend/app/api/agents.py`
- `backend/alembic/versions/0007_agents_resources.py`
- `backend/alembic/versions/0008_tool_invocations.py`
- `backend/tests/test_agents.py`
- `backend/tests/test_agent_runtime.py`
- `backend/tests/test_mcp_gateway.py`
- `backend/tests/test_tool_confirmation.py`

**Backend modify**

- `backend/pyproject.toml`
- `backend/app/models/__init__.py`
- `backend/app/models/conversation.py`
- `backend/app/schemas/conversation.py`
- `backend/app/api/conversations.py`
- `backend/app/api/messages.py`
- `backend/app/api/router.py`
- `backend/app/services/model_gateway.py`
- `backend/app/services/model.py`
- `backend/app/services/chat.py`
- `backend/app/main.py`
- `backend/app/worker/tasks.py`
- `backend/app/core/config.py`
- `.env.example`
- `README.md`

**Frontend create**

- `frontend/src/components/AgentSelector.vue`
- `frontend/src/components/ToolActivity.vue`
- `frontend/src/components/ToolConfirmationDialog.vue`
- `frontend/src/views/AdminAgentsView.vue`
- `frontend/src/views/AdminToolsView.vue`
- `frontend/src/views/AdminSkillsView.vue`
- `frontend/src/views/AdminMcpView.vue`
- `frontend/src/stores/agents.ts`
- `frontend/src/stores/adminAgents.ts`
- `frontend/src/stores/adminResources.ts`
- `frontend/tests/agents.spec.ts`
- `frontend/tests/admin-agents.spec.ts`
- `frontend/tests/tool-confirmation.spec.ts`
- `frontend/e2e/agents-mcp.spec.ts`

**Frontend modify**

- `frontend/src/layouts/AdminLayout.vue`
- `frontend/src/router/index.ts`
- `frontend/src/types/api.ts`
- `frontend/src/stores/chat.ts`
- `frontend/src/services/stream.ts`
- `frontend/src/views/ChatView.vue`
- `frontend/src/components/AppSidebar.vue`
- `frontend/src/components/MessageList.vue`
- `frontend/src/components/MessageBubble.vue`

---

### Task 1: Add Agent, skill, tool and MCP resource models

**Files:**
- Create: `backend/app/models/agent.py`
- Create: `backend/app/models/agent_resources.py`
- Create: `backend/alembic/versions/0007_agents_resources.py`
- Create: `backend/tests/test_agents.py`
- Modify: `backend/app/models/conversation.py`
- Modify: `backend/app/models/__init__.py`

**Interfaces:**
- Produces models: `Agent`, `AgentAssignment`, `Skill`, `BuiltinTool`, `McpServer`, `McpTool`, `AgentTool`, `AgentSkill`, `AgentMcpTool`.
- Produces: `Agent.kind`, `Agent.is_enabled`, `Agent.system_prompt`, `Agent.owner_id`.
- Produces: `Conversation.agent_id: UUID`.

- [ ] **Step 1: Write the failing default-Agent migration test**

```python
# backend/tests/test_agents.py
import uuid

from tests.helpers import register_and_approve_user


def test_conversation_requires_default_agent_id(client):
    register_and_approve_user(client, "agent@example.com", "Agent")
    conversation = client.post("/api/conversations", json={})
    assert conversation.status_code == 201
    assert uuid.UUID(conversation.json()["agent_id"])
```

This test will initially fail because `Conversation.agent_id` and Agent models do not exist.

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_agents.py::test_conversation_requires_default_agent_id -v`

Expected: FAIL because the conversation response has no `agent_id`.

- [ ] **Step 3: Implement the models**

```python
# backend/app/models/agent.py
class Agent(Base):
    __tablename__ = "agents"

    kind: Mapped[str] = mapped_column(String(16), default="expert")
    name: Mapped[str] = mapped_column(String(80), unique=True)
    description: Mapped[str] = mapped_column(Text, default="")
    system_prompt: Mapped[str] = mapped_column(Text, default="")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
```

`agent_assignments` has unique `(agent_id, user_id)`. `mcps` store encrypted URL credentials and `mcp_tools` store discovered schema/risk. Join tables have unique `(agent_id, resource_id)` constraints.

- [ ] **Step 4: Add `conversation.agent_id` and seed `琦琦`**

Migration adds the nullable column first, inserts the default Agent with a deterministic UUID constant, backfills conversations, then changes the column to non-null.

```python
DEFAULT_AGENT_ID = uuid.UUID("00000000-0000-0000-0000-000000000041")
op.bulk_insert(
    agent_table,
    [{
        "id": DEFAULT_AGENT_ID,
        "kind": "default",
        "name": "琦琦",
        "description": "XIAOWEI 的温暖默认助手",
        "system_prompt": "你叫琦琦，请温柔、准确、清晰地帮助用户。",
        "is_enabled": True,
    }],
)
```

- [ ] **Step 5: Update conversation schemas and creation**

`ConversationRead` returns `agent_id`. `ConversationCreate` accepts `agent_id: UUID | None`. When absent, the service loads the enabled default Agent `琦琦`.

- [ ] **Step 6: Run model and conversation tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_agents.py backend/tests/test_conversations.py -v`

Expected: PASS.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/models/agent.py backend/app/models/agent_resources.py backend/alembic/versions/0007_agents_resources.py backend/tests/test_agents.py backend/app/models/conversation.py backend/app/models/__init__.py backend/app/schemas/conversation.py backend/app/api/conversations.py
git commit -m "feat: add agent and resource registry"
```

### Task 2: Add admin Agent and resource APIs

**Files:**
- Create: `backend/app/services/agent_registry.py`
- Create: `backend/app/schemas/agent_admin.py`
- Create: `backend/app/api/admin_agents.py`
- Create: `backend/app/api/admin_resources.py`
- Modify: `backend/app/api/router.py`
- Modify: `backend/tests/test_agents.py`

**Interfaces:**
- Produces: `GET/POST/PATCH /api/admin/agents`.
- Produces: `PUT /api/admin/agents/{id}/assignments`.
- Produces CRUD APIs for `/api/admin/tools`, `/api/admin/skills` and `/api/admin/mcp-servers`.
- Produces: `async def require_agent_access(session, user, agent_id) -> Agent`.

- [ ] **Step 1: Write the failing assignment test**

```python
def test_agent_assignment_requires_active_user(client):
    client.post("/api/auth/login", json={
        "email": "root@example.com",
        "password": "correct-horse-battery",
    })
    expert = client.post("/api/admin/agents", json={
        "name": "文案专家",
        "description": "擅长文案",
        "system_prompt": "你是文案专家。",
    }).json()

    user = client.post("/api/auth/register", json={
        "email": "writer@example.com",
        "display_name": "Writer",
        "password": "correct-horse-battery",
    }).json()
    refused = client.put(
        f"/api/admin/agents/{expert['id']}/assignments",
        json={"user_ids": [user["id"]]},
    )
    assert refused.status_code == 409

    client.get(f"/api/admin/users/{user['id']}/approve")
    accepted = client.put(
        f"/api/admin/agents/{expert['id']}/assignments",
        json={"user_ids": [user["id"]]},
    )
    assert accepted.status_code == 200
    assert accepted.json()["user_ids"] == [user["id"]]
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_agents.py::test_agent_assignment_requires_active_user -v`

Expected: FAIL because admin Agent APIs do not exist.

- [ ] **Step 3: Implement Agent registry services**

Enforce:

- Default Agent cannot be deleted or renamed.
- Expert names are unique.
- Assignment targets must be `active` users.
- Only enabled Agents appear in `/api/agents/available`.
- Default Agent is visible to every active user.

Record every Agent create/update/assignment in `admin_audit_logs`.

- [ ] **Step 4: Implement resource APIs**

Skills accept `name`, `description`, `instructions`, `is_enabled`. Built-in tools accept only a stable identifier and enabled state from a server-side allowlist. MCP server create/update accepts name, URL and optional encrypted auth token; raw credentials never return.

- [ ] **Step 5: Run Agent tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_agents.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/services/agent_registry.py backend/app/schemas/agent_admin.py backend/app/api/admin_agents.py backend/app/api/admin_resources.py backend/app/api/router.py backend/tests/test_agents.py
git commit -m "feat: add agent and resource administration"
```

### Task 3: Add accessible-Agent listing and new-conversation selection

**Files:**
- Create: `backend/app/schemas/agent.py`
- Create: `backend/app/api/agents.py`
- Create: `frontend/src/components/AgentSelector.vue`
- Create: `frontend/src/stores/agents.ts`
- Create: `frontend/tests/agents.spec.ts`
- Modify: `backend/app/api/router.py`
- Modify: `frontend/src/types/api.ts`
- Modify: `frontend/src/stores/chat.ts`
- Modify: `frontend/src/components/AppSidebar.vue`

**Interfaces:**
- Produces: `GET /api/agents/available -> {items: AvailableAgent[]}`.
- Produces: `createConversation(title?: string, agentId?: string)`.
- Produces: selected Agent persists for the next new conversation only.

- [ ] **Step 1: Write the failing Agent availability test**

```python
from tests.helpers import register_and_approve_user


def test_available_agents_lists_default_and_assigned_expert(client):
    client.post("/api/auth/login", json={
        "email": "root@example.com",
        "password": "correct-horse-battery",
    })
    expert = client.post("/api/admin/agents", json={
        "name": "文案专家",
        "description": "擅长文案",
        "system_prompt": "你是文案专家。",
    }).json()
    client.post("/api/auth/logout")
    user = register_and_approve_user(client, "available@example.com", "Available")
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={
        "email": "root@example.com",
        "password": "correct-horse-battery",
    })
    client.put(
        f"/api/admin/agents/{expert['id']}/assignments",
        json={"user_ids": [user["id"]]},
    )
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={
        "email": "available@example.com",
        "password": "correct-horse-battery",
    })

    response = client.get("/api/agents/available")
    assert response.status_code == 200
    assert response.json()["items"][0]["name"] == "琦琦"
    assert response.json()["items"][0]["kind"] == "default"
    assert {item["name"] for item in response.json()["items"]} == {"琦琦", "文案专家"}
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_agents.py::test_available_agents_lists_default_and_assigned_expert -v`

Expected: FAIL with 404.

- [ ] **Step 3: Implement the available-Agent endpoint**

Return default Agent plus assigned enabled expert Agents, ordered by default first then name. Do not expose system prompts or resource secrets.

- [ ] **Step 4: Write the failing frontend selection test**

```typescript
// frontend/tests/agents.spec.ts
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, expect, it, vi } from "vitest";
import { useAgentStore } from "../src/stores/agents";

it("keeps the selected accessible agent for new conversations", async () => {
  setActivePinia(createPinia());
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
    new Response(JSON.stringify({ items: [
      { id: "a1", name: "琦琦", description: "", kind: "default" },
      { id: "a2", name: "文案专家", description: "", kind: "expert" },
    ]}), { status: 200, headers: { "Content-Type": "application/json" } }),
  ));
  const store = useAgentStore();
  await store.load();
  store.select("a2");
  expect(store.selectedId).toBe("a2");
});
```

- [ ] **Step 5: Implement the selector and conversation request**

`AgentSelector.vue` shows name and description, defaults to `琦琦`, and is rendered near the new-conversation action. `createConversation` sends `agent_id` when selected.

When opening or sending to an existing conversation returns `agent_unavailable` or `agent_access_denied`, `ChatView` keeps the message history visible and replaces the composer with a read-only notice naming the unavailable Agent.

- [ ] **Step 6: Run frontend Agent tests**

Run: `npm test --prefix frontend -- --run frontend/tests/agents.spec.ts`

Expected: PASS.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/schemas/agent.py backend/app/api/agents.py backend/app/api/router.py frontend/src/components/AgentSelector.vue frontend/src/stores/agents.ts frontend/tests/agents.spec.ts frontend/src/types/api.ts frontend/src/stores/chat.ts frontend/src/components/AppSidebar.vue
git commit -m "feat: select an accessible agent for new conversations"
```

### Task 4: Add lazy skills and the built-in tool loop

**Files:**
- Create: `backend/app/services/tool_registry.py`
- Create: `backend/app/services/agent_runtime.py`
- Create: `backend/tests/test_agent_runtime.py`
- Modify: `backend/app/services/model_gateway.py`
- Modify: `backend/app/services/model.py`
- Modify: `backend/app/services/chat.py`
- Modify: `backend/app/api/messages.py`

**Interfaces:**
- Extend `ModelStreamChunk` with `tool_calls: list[ToolCall]`.
- Produces `@dataclass ToolCall(id, name, arguments)`.
- Produces `class ToolConfirmationRequired(Exception)` with `invocation: dict[str, object]`.
- Produces:

```python
@dataclass(frozen=True)
class SkillSnapshot:
    name: str
    description: str
    instructions: str


@dataclass(frozen=True)
class AgentSnapshot:
    agent_id: uuid.UUID
    name: str
    system_prompt: str
    skills: tuple[SkillSnapshot, ...]
    tool_schemas: tuple[dict[str, object], ...]


class AgentRuntime:
    async def stream(
        self,
        *,
        snapshot: AgentSnapshot,
        conversation_id: uuid.UUID,
        messages: list[dict[str, object]],
        quota: TokenQuota,
    ) -> AsyncIterator[str]: ...
```

- [ ] **Step 1: Write the failing tool-loop test**

```python
from dataclasses import dataclass

from app.services.model import ModelStreamChunk, ToolCall


class ScriptedGateway:
    def __init__(self, chunks):
        self.chunks = list(chunks)
        self.calls = []

    async def stream(self, messages, *, max_tokens, tools=None):
        self.calls.append({"messages": messages, "tools": tools or []})
        yield self.chunks.pop(0)


class FakeToolRegistry:
    async def execute(self, tool_call, *, snapshot):
        return "完整文案润色技能指令"


class FakeQuota:
    async def reserve(self, *, estimated_tokens):
        return estimated_tokens

    async def settle(self, **kwargs):
        return None


@dataclass(frozen=True)
class FakeSkill:
    name: str = "文案润色"
    description: str = "润色文字"
    instructions: str = "保持语气自然"


@dataclass(frozen=True)
class FakeSnapshot:
    agent_id: uuid.UUID = uuid.UUID("00000000-0000-0000-0000-000000000041")
    name: str = "琦琦"
    system_prompt: str = "你是琦琦"
    skills: tuple = (FakeSkill(),)
    tool_schemas: tuple = ({
        "type": "function",
        "function": {"name": "load_skill", "parameters": {"type": "object"}},
    },)


@pytest.mark.asyncio
async def test_agent_runtime_executes_load_skill_and_returns_model_answer():
    gateway = ScriptedGateway([
        ModelStreamChunk(tool_calls=[ToolCall(
            id="call-1",
            name="load_skill",
            arguments='{"name":"文案润色"}',
        )]),
        ModelStreamChunk(content="已经按技能润色"),
    ])
    runtime = AgentRuntime(gateway=gateway, tools=FakeToolRegistry())
    chunks = [
        chunk
        async for chunk in runtime.stream(
            snapshot=FakeSnapshot(),
            conversation_id=uuid.uuid4(),
            messages=[{"role": "user", "content": "润色"}],
            quota=FakeQuota(),
        )
    ]
    assert "已经按技能润色" in "".join(chunks)
    assert gateway.calls[0]["tools"][0]["function"]["name"] == "load_skill"


def test_agent_edit_affects_the_next_existing_conversation_message(client):
    from tests.helpers import register_and_approve_user

    client.post("/api/auth/login", json={
        "email": "root@example.com",
        "password": "correct-horse-battery",
    })
    expert = client.post("/api/admin/agents", json={
        "name": "文案专家",
        "description": "擅长文案",
        "system_prompt": "旧提示词",
    }).json()
    client.post("/api/auth/logout")
    user = register_and_approve_user(client, "edit@example.com", "Edit")
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={
        "email": "root@example.com",
        "password": "correct-horse-battery",
    })
    client.put(
        f"/api/admin/agents/{expert['id']}/assignments",
        json={"user_ids": [user["id"]]},
    )
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={
        "email": "edit@example.com",
        "password": "correct-horse-battery",
    })
    conversation = client.post(
        "/api/conversations",
        json={"agent_id": expert["id"]},
    ).json()
    client.post(
        f"/api/conversations/{conversation['id']}/messages/stream",
        json={"content": "第一轮"},
    )

    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={
        "email": "root@example.com",
        "password": "correct-horse-battery",
    })
    client.patch(
        f"/api/admin/agents/{expert['id']}",
        json={"system_prompt": "新提示词"},
    )
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={
        "email": "edit@example.com",
        "password": "correct-horse-battery",
    })
    client.post(
        f"/api/conversations/{conversation['id']}/messages/stream",
        json={"content": "第二轮"},
    )

    system_content = client.app.state.model.calls[-1][0]["content"]
    assert "新提示词" in system_content
    assert "旧提示词" not in system_content
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_agent_runtime.py -v`

Expected: FAIL because the runtime does not exist.

- [ ] **Step 3: Parse tool calls from the streaming API**

Accumulate each streamed `delta.tool_calls[index]` by `index` and `id`, concatenating function-name and argument fragments. Yield one final `ToolCall` object per tool.

- [ ] **Step 4: Implement the bounded tool loop**

Before constructing the snapshot for each message, load the conversation's Agent from MySQL and call `require_agent_access`. If the Agent is disabled, the user assignment was revoked, or the default Agent is missing, return `403` with `agent_unavailable` or `agent_access_denied`; do not use a cached snapshot from an earlier message.

For each round:

1. Reserve quota for the next model call.
2. Call the fixed gateway with the Agent tool schemas.
3. Append streamed text as SSE deltas.
4. If no tool calls, finish.
5. Validate each tool against the Agent snapshot.
6. Execute in order, truncate the result to 16000 characters, persist a sanitized `ToolInvocation`, and append a `tool` message.
7. Stop at 6 rounds, or 12 if an admin configured the higher level.

Implement `load_skill` by looking up only bound enabled skills and returning their Markdown instructions.

Register `document_search` as the first configurable business tool. It uses the existing `retrieve_chunks` service for the current conversation, accepts `{"query": string, "top_k": integer}`, clamps `top_k` to `1..6`, and returns citation dictionaries plus their excerpts. It does not read attachments from other conversations.

- [ ] **Step 5: Run runtime tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_agent_runtime.py backend/tests/test_chat_stream.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/services/tool_registry.py backend/app/services/agent_runtime.py backend/tests/test_agent_runtime.py backend/app/services/model_gateway.py backend/app/services/model.py backend/app/services/chat.py backend/app/api/messages.py
git commit -m "feat: add skills and the bounded agent tool loop"
```

### Task 5: Add remote MCP discovery and invocation

**Files:**
- Create: `backend/app/services/mcp_gateway.py`
- Create: `backend/tests/test_mcp_gateway.py`
- Modify: `backend/pyproject.toml`
- Modify: `backend/app/models/agent_resources.py`
- Modify: `backend/app/api/admin_resources.py`
- Modify: `backend/app/services/agent_runtime.py`
- Modify: `backend/app/core/config.py`
- Modify: `.env.example`
- Modify: `README.md`

**Interfaces:**
- Produces: `validate_mcp_url(url: str, *, allow_private: bool) -> None`.
- Produces: `@dataclass DiscoveredMcpTool(name, description, input_schema)`.
- Produces: `class McpGateway` with `discover(server)`, `call_tool(server, tool, arguments)`.
- Adds dependency: `mcp>=1.0,<2`.

- [ ] **Step 1: Write the failing SSRF test**

```python
# backend/tests/test_mcp_gateway.py
import pytest
from app.services.mcp_gateway import validate_mcp_url


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/mcp",
    "http://10.0.0.8/mcp",
    "http://169.254.169.254/mcp",
    "http://localhost/mcp",
])
def test_mcp_rejects_private_targets_by_default(url):
    with pytest.raises(ValueError, match="private"):
        validate_mcp_url(url, allow_private=False)
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_gateway.py -v`

Expected: FAIL because the service does not exist.

- [ ] **Step 3: Implement URL validation and the MCP client**

Resolve hostnames before validation and validate every redirect target. Use `https` in production and `http` only in tests. Implement discovery with the official MCP client using Streamable HTTP and close each session after the operation.

Persist discovered tools with:

- `server_id`
- `name`
- `description`
- `input_schema`
- `risk_level`
- `is_enabled`

If risk level is absent, store `side_effecting`.

Add `mcp_allow_private_targets: bool = False` to `Settings` and document:

```dotenv
MCP_ALLOW_PRIVATE_TARGETS=false
```

README must state that only remote Streamable HTTP MCP is supported and private targets remain disabled unless an operator explicitly changes this value.

- [ ] **Step 4: Add discovery and testing APIs**

`POST /api/admin/mcp-servers/{id}/test` returns connection status without credentials. `POST /api/admin/mcp-servers/{id}/discover` upserts discovered tools while preserving administrator overrides for enabled state and risk level.

Record `mcp_server_tested`, `mcp_tools_discovered`, `mcp_tool_risk_updated` and service enable/disable changes in `admin_audit_logs`.

- [ ] **Step 5: Integrate MCP tool execution**

For read-only tools, call `McpGateway.call_tool` and return the structured result. For side-effecting tools, throw `ToolConfirmationRequired` with the pending invocation payload; Task 6 handles the pause and confirmation.

- [ ] **Step 6: Run MCP tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_mcp_gateway.py backend/tests/test_agent_runtime.py -v`

Expected: PASS.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/services/mcp_gateway.py backend/tests/test_mcp_gateway.py backend/pyproject.toml backend/app/models/agent_resources.py backend/app/api/admin_resources.py backend/app/services/agent_runtime.py backend/app/core/config.py .env.example README.md
git commit -m "feat: add remote MCP discovery and tool execution"
```

### Task 6: Add side-effect confirmation flow

**Files:**
- Create: `backend/app/models/tool_invocation.py`
- Create: `backend/alembic/versions/0008_tool_invocations.py`
- Create: `backend/tests/test_tool_confirmation.py`
- Create: `frontend/src/components/ToolConfirmationDialog.vue`
- Create: `frontend/src/components/ToolActivity.vue`
- Create: `frontend/tests/tool-confirmation.spec.ts`
- Modify: `backend/app/api/messages.py`
- Modify: `backend/app/services/agent_runtime.py`
- Modify: `frontend/src/services/stream.ts`
- Modify: `frontend/src/stores/chat.ts`
- Modify: `frontend/src/components/MessageBubble.vue`

**Interfaces:**
- Produces SSE:

```json
{
  "event": "tool_confirmation_required",
  "data": {
    "confirmation_id": "uuid",
    "tool_name": "send_report",
    "arguments_summary": {"channel": "email"},
    "expires_at": "2026-11-29T12:05:00Z"
  }
}
```

- Produces: `POST /api/conversations/{conversation_id}/tool-confirmations/{confirmation_id}` with `{"approved": true|false}`.
- Produces `tool_invocations` records for proposed, approved, denied, completed and failed calls.

- [ ] **Step 1: Write the failing approval test**

```python
from tests.helpers import register_and_approve_user


def test_side_effect_confirmation_requires_same_conversation_owner(client):
    register_and_approve_user(client, "confirm@example.com", "Confirm")
    conversation_id = client.post("/api/conversations", json={}).json()["id"]

    response = client.post(
        f"/api/conversations/{conversation_id}/tool-confirmations/{uuid.uuid4()}",
        json={"approved": True},
    )
    assert response.status_code == 404
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_tool_confirmation.py -v`

Expected: FAIL with 404 because the route does not exist.

- [ ] **Step 3: Implement Redis confirmation records**

Store:

```python
{
    "conversation_id": str(conversation_id),
    "user_id": str(user_id),
    "tool_name": tool_name,
    "arguments": arguments,
    "approved": None,
}
```

at `tool-confirmation:{confirmation_id}` with a 300-second TTL. The endpoint verifies conversation ownership, writes `approved=true|false`, and never returns raw arguments.

- [ ] **Step 4: Pause and resume the runtime**

When a side-effect tool is requested, persist the proposed invocation, yield `tool_confirmation_required`, and poll Redis every 250 ms for at most 300 seconds. If approved, execute once. If denied or expired, append the denial as a tool result and continue the model loop.

- [ ] **Step 5: Add frontend handling**

Extend `streamChat` handlers with `onToolConfirmationRequired`, `onToolStarted` and `onToolFinished`. The dialog shows the Agent, tool name and redacted argument summary. Approval and denial call the confirmation endpoint with the active conversation ID.

- [ ] **Step 6: Run confirmation tests**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests/test_tool_confirmation.py -v
npm test --prefix frontend -- --run frontend/tests/tool-confirmation.spec.ts
```

Expected: PASS.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/models/tool_invocation.py backend/alembic/versions/0008_tool_invocations.py backend/tests/test_tool_confirmation.py frontend/src/components/ToolConfirmationDialog.vue frontend/src/components/ToolActivity.vue frontend/tests/tool-confirmation.spec.ts backend/app/api/messages.py backend/app/services/agent_runtime.py frontend/src/services/stream.ts frontend/src/stores/chat.ts frontend/src/components/MessageBubble.vue
git commit -m "feat: confirm side-effecting agent tools"
```

### Task 7: Add Agent, tool, skill and MCP admin pages

**Files:**
- Create: `frontend/src/views/AdminAgentsView.vue`
- Create: `frontend/src/views/AdminToolsView.vue`
- Create: `frontend/src/views/AdminSkillsView.vue`
- Create: `frontend/src/views/AdminMcpView.vue`
- Create: `frontend/src/stores/adminAgents.ts`
- Create: `frontend/src/stores/adminResources.ts`
- Create: `frontend/tests/admin-agents.spec.ts`
- Create: `frontend/e2e/agents-mcp.spec.ts`
- Modify: `frontend/src/layouts/AdminLayout.vue`
- Modify: `frontend/src/router/index.ts`

**Interfaces:**
- Produces routes `/admin/agents`, `/admin/tools`, `/admin/skills`, `/admin/mcp`.
- Consumes all Phase 3 backend APIs.

- [ ] **Step 1: Write the failing admin Agent store test**

```typescript
// frontend/tests/admin-agents.spec.ts
it("updates an expert agent in place", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
    new Response(JSON.stringify({
      id: "a2", name: "文案专家", description: "新描述",
      kind: "expert", is_enabled: true,
    }), { status: 200, headers: { "Content-Type": "application/json" } }),
  ));
  const store = useAdminAgentsStore();
  store.items = [{
    id: "a2", name: "文案专家", description: "旧描述",
    kind: "expert", is_enabled: true,
  }];
  await store.update("a2", { description: "新描述" });
  expect(store.items[0].description).toBe("新描述");
});
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `npm test --prefix frontend -- --run frontend/tests/admin-agents.spec.ts`

Expected: FAIL because `useAdminAgentsStore` is missing.

- [ ] **Step 3: Implement the admin stores and pages**

`AdminAgentsView` supports create/edit/enable/disable, resource selection and multi-user assignment. The default row `琦琦` has no delete or rename controls.

`AdminToolsView` exposes only registered built-in tools. `AdminSkillsView` edits Markdown instructions. `AdminMcpView` adds Streamable HTTP servers, configures encrypted authentication, tests connections, discovers tools and sets each tool to `read_only` or `side_effecting`.

- [ ] **Step 4: Add the Agent/MCP Playwright scenario**

```typescript
// frontend/e2e/agents-mcp.spec.ts
test("assigned expert agent is selectable for a new conversation", async ({ page }) => {
  await loginAsAdmin(page);
  await page.goto("/admin/agents");
  await page.getByRole("button", { name: "新建专家 Agent" }).click();
  await page.getByLabel("名称").fill("文案专家");
  await page.getByLabel("系统提示词").fill("你是文案专家。");
  await page.getByRole("button", { name: "保存并启用" }).click();
  await page.getByRole("button", { name: "分配用户" }).click();
  await page.getByLabel("writer@example.com").check();
  await page.getByRole("button", { name: "确认分配" }).click();

  await loginAsUser(page, "writer@example.com");
  await page.getByRole("button", { name: "新建对话" }).click();
  await page.getByRole("combobox", { name: "选择 Agent" }).selectOption({ label: "文案专家" });
  await page.getByRole("button", { name: "开始对话" }).click();
  await expect(page.getByText("文案专家")).toBeVisible();
});
```

Define `loginAsAdmin` and `loginAsUser` helpers in the test file using the form labels from `AuthView.vue`.

- [ ] **Step 5: Run the full phase gate**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -v
npm test --prefix frontend
npm run typecheck --prefix frontend
npm run build --prefix frontend
docker compose config --quiet
```

Expected: all commands pass.

- [ ] **Step 6: Run end-to-end tests**

Run:

```powershell
$env:DEEPSEEK_MOCK = "true"
npm run test:e2e --prefix frontend
```

Expected: existing chat/attachment tests and all new admin, quota, memory, Agent and MCP scenarios pass.

- [ ] **Step 7: Commit**

```powershell
git add frontend/src/views/AdminAgentsView.vue frontend/src/views/AdminToolsView.vue frontend/src/views/AdminSkillsView.vue frontend/src/views/AdminMcpView.vue frontend/src/stores/adminAgents.ts frontend/src/stores/adminResources.ts frontend/tests/admin-agents.spec.ts frontend/e2e/agents-mcp.spec.ts frontend/src/layouts/AdminLayout.vue frontend/src/router/index.ts
git commit -m "feat: complete agent and MCP administration"
```
