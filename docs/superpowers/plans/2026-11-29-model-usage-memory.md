# XIAOWEI Model, Token Usage and Memory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace static model configuration with the fixed `4.1flash` gateway, add encrypted credentials, enforce cumulative conversation Token quotas, persist usage events, and implement rolling-summary conversation memory.

**Architecture:** Add a runtime model configuration row and encrypted secret store, then route every model call through a quota-aware gateway. A separate memory module builds token-bounded context and compacts completed turns into a persisted rolling summary.

**Tech Stack:** FastAPI, SQLAlchemy 2, Alembic, cryptography AES-GCM, httpx, ARQ, Vue 3, Pinia, Vitest.

**Spec:** `docs/superpowers/specs/2026-11-29-admin-and-agent-platform-design.md`

## Global Constraints

- The model name is permanently `4.1flash`; no API or UI may change it.
- The initial per-conversation lifetime quota is exactly `500000`.
- All model calls count toward the conversation quota.
- Reserve estimated `input + max_output` before the upstream call and reconcile actual provider usage afterward.
- Never persist or log a plaintext API key.
- Recent full turns take priority over the rolling summary.
- Memory summary model calls use `4.1flash` and `purpose=memory_summary`.
- Existing conversation, attachment and SSE behavior must remain functional.

## File Structure

**Backend create**

- `backend/app/core/secrets.py`
- `backend/app/models/runtime_config.py`
- `backend/app/models/system_settings.py`
- `backend/app/models/token_usage.py`
- `backend/app/models/conversation_memory.py`
- `backend/app/services/model_gateway.py`
- `backend/app/services/token_quota.py`
- `backend/app/services/memory.py`
- `backend/app/schemas/model_admin.py`
- `backend/app/api/admin_model.py`
- `backend/app/api/admin_usage.py`
- `backend/alembic/versions/0004_runtime_model.py`
- `backend/alembic/versions/0005_token_ledger.py`
- `backend/alembic/versions/0006_conversation_memory.py`
- `backend/tests/test_secret_store.py`
- `backend/tests/test_model_gateway.py`
- `backend/tests/test_admin_model.py`
- `backend/tests/test_token_quota.py`
- `backend/tests/test_memory.py`

**Backend modify**

- `backend/app/core/config.py`
- `backend/app/main.py`
- `backend/app/models/__init__.py`
- `backend/app/models/conversation.py`
- `backend/app/models/message.py`
- `backend/app/services/model.py`
- `backend/app/services/chat.py`
- `backend/app/api/messages.py`
- `backend/app/api/router.py`
- `backend/app/worker/tasks.py`
- `backend/tests/conftest.py`
- `backend/tests/test_model_client.py`
- `backend/tests/test_chat_stream.py`
- `.env.example`
- `README.md`

**Frontend create**

- `frontend/src/views/AdminModelView.vue`
- `frontend/src/views/AdminUsageView.vue`
- `frontend/src/views/AdminSettingsView.vue`
- `frontend/src/components/ConversationQuota.vue`
- `frontend/src/stores/adminModel.ts`
- `frontend/src/stores/adminUsage.ts`
- `frontend/tests/token-usage.spec.ts`
- `frontend/e2e/admin-model-usage.spec.ts`

**Frontend modify**

- `frontend/src/layouts/AdminLayout.vue`
- `frontend/src/router/index.ts`
- `frontend/src/types/api.ts`
- `frontend/src/stores/chat.ts`
- `frontend/src/views/ChatView.vue`

---

### Task 1: Add encrypted runtime model configuration

**Files:**
- Create: `backend/app/core/secrets.py`
- Create: `backend/app/models/runtime_config.py`
- Create: `backend/alembic/versions/0004_runtime_model.py`
- Create: `backend/tests/test_secret_store.py`
- Modify: `backend/app/core/config.py`
- Modify: `backend/app/models/__init__.py`
- Modify: `backend/tests/conftest.py`

**Interfaces:**
- Produces: `class SecretCipher` with `encrypt(value: str) -> str` and `decrypt(value: str) -> str`.
- Produces: `RuntimeModelConfig(id, base_url, model_name, context_token_limit, api_key_ciphertext, api_key_hint, last_test_status, updated_by_id)`.
- Produces: `SystemSettings` singleton with `default_conversation_token_limit`, `recent_token_budget`, `summary_token_budget`, `output_token_reserve`, `warning_threshold`, `tool_timeout_seconds`, `max_tool_rounds`.
- Produces: `async def import_legacy_model_key(session, cipher, settings) -> None`.
- Produces setting: `secret_encryption_key: str`.

- [ ] **Step 1: Write the failing encryption test**

```python
# backend/tests/test_secret_store.py
from app.core.secrets import SecretCipher


def test_secret_cipher_round_trips_without_exposing_plaintext():
    cipher = SecretCipher("test-master-key-with-at-least-32-characters")
    encrypted = cipher.encrypt("sk-live-secret")

    assert "sk-live-secret" not in encrypted
    assert cipher.decrypt(encrypted) == "sk-live-secret"
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_secret_store.py -v`

Expected: FAIL because `app.core.secrets` does not exist.

- [ ] **Step 3: Implement AES-GCM encryption**

```python
# backend/app/core/secrets.py
import base64
import hashlib
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class SecretCipher:
    def __init__(self, master_key: str) -> None:
        self._key = hashlib.sha256(master_key.encode("utf-8")).digest()

    def encrypt(self, value: str) -> str:
        nonce = AESGCM.generate_key(bit_length=96)
        encrypted = AESGCM(self._key).encrypt(
            nonce,
            value.encode("utf-8"),
            b"xiaowei-secret-v1",
        )
        return base64.urlsafe_b64encode(nonce + encrypted).decode("ascii")

    def decrypt(self, value: str) -> str:
        payload = base64.urlsafe_b64decode(value.encode("ascii"))
        return AESGCM(self._key).decrypt(
            payload[:12],
            payload[12:],
            b"xiaowei-secret-v1",
        ).decode("utf-8")
```

- [ ] **Step 4: Add the runtime config table**

The migration creates `runtime_model_config` with a unique `singleton_key` equal to `"global"`, `context_token_limit` as a positive integer, and nullable encrypted key fields. It also creates `system_settings` with the same singleton key and seeds the approved defaults: `500000`, `12000`, `4000`, `4000`, `80`, `30`, and `6`. It seeds no API key.

Add `secret_encryption_key` to `Settings` and provide a fixed test value through `conftest.py`. Production must supply the environment value.

`import_legacy_model_key` runs once during backend and worker startup. When no runtime row or encrypted key exists and `settings.deepseek_api_key` is non-empty, it encrypts that value into the runtime row. It never overwrites an existing encrypted key.

Add to `.env.example`:

```dotenv
SECRET_ENCRYPTION_KEY=replace-with-at-least-32-random-characters
```

Document that changing this value without re-encrypting stored credentials makes them unreadable.

- [ ] **Step 5: Run the test**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_secret_store.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/core/secrets.py backend/app/models/runtime_config.py backend/app/models/system_settings.py backend/alembic/versions/0004_runtime_model.py backend/tests/test_secret_store.py backend/app/core/config.py backend/app/models/__init__.py backend/tests/conftest.py .env.example README.md
git commit -m "feat: add encrypted model configuration"
```

### Task 2: Add the fixed-model gateway

**Files:**
- Create: `backend/app/services/model_gateway.py`
- Create: `backend/tests/test_model_gateway.py`
- Modify: `backend/app/services/model.py`
- Modify: `backend/app/main.py`
- Modify: `backend/app/worker/tasks.py`
- Modify: `backend/tests/test_model_client.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) class ModelRuntimeConfig`.
- Produces:

```python
class ModelGateway(Protocol):
    async def stream(
        self,
        messages: list[dict[str, object]],
        *,
        max_tokens: int,
        tools: list[dict[str, object]] | None = None,
    ) -> AsyncIterator[ModelStreamChunk]: ...
```

- Produces: `async def load_runtime_model(session, cipher) -> ModelRuntimeConfig`.
- Produces: `async def test_connection(config: ModelRuntimeConfig, *, transport=None) -> None`.

- [ ] **Step 1: Write the failing request-shape test**

```python
# backend/tests/test_model_gateway.py
import json
import httpx
import pytest

from app.services.model_gateway import FixedModelGateway, ModelRuntimeConfig


@pytest.mark.asyncio
async def test_gateway_always_sends_41flash_and_max_tokens():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.read()))
        return httpx.Response(
            200,
            text=(
                'data: {"choices":[{"delta":{"content":"好"}}]}\n\n'
                'data: {"choices":[],"usage":{"prompt_tokens":2,"completion_tokens":1}}\n\n'
                "data: [DONE]\n\n"
            ),
        )

    gateway = FixedModelGateway(
        ModelRuntimeConfig(
            base_url="https://model.example/v1",
            api_key="secret",
            context_token_limit=32000,
        ),
        transport=httpx.MockTransport(handler),
    )
    chunks = [
        chunk
        async for chunk in gateway.stream(
            [{"role": "user", "content": "hi"}],
            max_tokens=512,
        )
    ]

    assert seen["model"] == "4.1flash"
    assert seen["max_tokens"] == 512
    assert "".join(chunk.content for chunk in chunks) == "好"
    assert chunks[-1].usage == {"prompt_tokens": 2, "completion_tokens": 1}
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_model_gateway.py -v`

Expected: FAIL because the gateway does not exist.

- [ ] **Step 3: Implement the gateway**

Move the existing streaming parser into `FixedModelGateway`. Always send `model="4.1flash"`, `max_tokens`, `stream=true`, and `stream_options.include_usage=true`. Map upstream 401/403 to `ModelAuthFailed`, 429/5xx to `ModelUnavailable`, and connection failures to `ModelUnavailable`.

`load_runtime_model` reads the singleton row and decrypts the key. It raises `ModelNotConfigured` when no row, key, or valid context limit exists.

- [ ] **Step 4: Inject a configurable gateway factory**

Modify `create_app` so tests can still inject a `ChatModel`. In production, `app.state.model_factory` reads the database configuration for each request; the worker startup creates the same cipher and gateway loader.

- [ ] **Step 5: Run model tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_model_gateway.py backend/tests/test_model_client.py -v`

Expected: PASS after existing parser tests are updated to omit the old model argument.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/services/model_gateway.py backend/tests/test_model_gateway.py backend/app/services/model.py backend/app/main.py backend/app/worker/tasks.py backend/tests/test_model_client.py
git commit -m "feat: route model calls through the fixed 4.1flash gateway"
```

### Task 3: Add the conversation Token ledger and quota service

**Files:**
- Create: `backend/app/models/token_usage.py`
- Create: `backend/app/services/token_quota.py`
- Create: `backend/alembic/versions/0005_token_ledger.py`
- Create: `backend/tests/test_token_quota.py`
- Modify: `backend/app/models/conversation.py`
- Modify: `backend/app/models/__init__.py`
- Modify: `backend/app/api/conversations.py`

**Interfaces:**
- Produces: `Conversation.token_limit: int`.
- Produces: `ConversationUsage` with `used_input_tokens`, `used_output_tokens`, `used_total_tokens`, `reserved_tokens`, `revision`.
- Produces: `TokenUsageEvent`.
- Produces a request-scoped `TokenQuota` adapter with `reserve(*, estimated_tokens) -> int` and `settle(*, input_tokens, output_tokens, reserved_tokens, purpose, estimated, status, message_id=None) -> None`.
- Produces:

```python
async def reserve_tokens(
    session: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    estimated_tokens: int,
) -> int: ...

async def settle_tokens(
    session: AsyncSession,
    *,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
    message_id: uuid.UUID | None,
    purpose: str,
    input_tokens: int,
    output_tokens: int,
    reserved_tokens: int,
    estimated: bool,
    status: str,
) -> None: ...
```

- [ ] **Step 1: Write failing quota tests**

```python
# backend/tests/test_token_quota.py
import pytest
from app.models import Conversation, ConversationUsage, User
from app.services.token_quota import QuotaExceeded, reserve_tokens


@pytest.mark.asyncio
async def test_reservation_prevents_over_budget(isolated_sessionmaker):
    async with isolated_sessionmaker() as session:
        user = User(email="q@example.com", display_name="Q", password_hash="x")
        conversation = Conversation(user=user, title="Q", token_limit=100)
        session.add(conversation)
        await session.commit()
        await session.refresh(conversation)
        session.add(ConversationUsage(conversation_id=conversation.id))
        await session.commit()

    async with isolated_sessionmaker() as session:
        await reserve_tokens(
            session,
            conversation_id=conversation.id,
            estimated_tokens=70,
        )

    with pytest.raises(QuotaExceeded) as error:
        async with isolated_sessionmaker() as session:
            await reserve_tokens(
                session,
                conversation_id=conversation.id,
                estimated_tokens=40,
            )
    assert getattr(error.value, "code", "") == "conversation_quota_exhausted"
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_token_quota.py -v`

Expected: FAIL because quota models and service do not exist.

- [ ] **Step 3: Create the migration and models**

Migration `0005_token_ledger` adds `conversations.token_limit` with server default `500000`, creates `conversation_usage` with a unique `conversation_id`, and creates `token_usage_events` with indexes on `(user_id, created_at)`, `(conversation_id, created_at)`, and `(agent_id, created_at)`.

Use a nullable `agent_id` in this phase; Phase 3 supplies Agent values.

Change `create_conversation` to read `SystemSettings.default_conversation_token_limit` and write that value to the new conversation. Existing conversations keep their stored value when the global default changes.

- [ ] **Step 4: Implement row-locking reservation and settlement**

`reserve_tokens` selects the conversation and usage row with `with_for_update()`, calculates `used_total_tokens + reserved_tokens + estimated_tokens`, raises a typed `QuotaExceeded` error when it exceeds `token_limit`, and commits the increased reservation.

`settle_tokens` decrements the exact reservation, adds actual or conservative estimated values, increments `revision`, and inserts one immutable event in the same transaction.

- [ ] **Step 5: Run quota tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_token_quota.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/models/token_usage.py backend/app/services/token_quota.py backend/alembic/versions/0005_token_ledger.py backend/tests/test_token_quota.py backend/app/models/conversation.py backend/app/models/__init__.py backend/app/api/conversations.py
git commit -m "feat: add conversation token quota ledger"
```

### Task 4: Enforce quota in chat and regeneration

**Files:**
- Modify: `backend/app/api/messages.py`
- Modify: `backend/app/services/chat.py`
- Modify: `backend/app/api/admin.py`
- Modify: `backend/app/schemas/admin.py`
- Modify: `backend/tests/test_chat_stream.py`
- Modify: `frontend/src/types/api.ts`

**Interfaces:**
- Consumes: `reserve_tokens`, `settle_tokens`, `ModelGateway`.
- Produces SSE usage in `done` and stable error code `conversation_quota_exhausted`.

- [ ] **Step 1: Write the failing over-quota API test**

```python
from tests.helpers import register_and_approve_user


def test_quota_exhaustion_prevents_upstream_call(client):
    register_and_approve_user(client, "quota@example.com", "Quota")
    conversation_id = client.post("/api/conversations", json={}).json()["id"]
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={
        "email": "root@example.com",
        "password": "correct-horse-battery",
    })
    assert client.patch(
        f"/api/admin/conversations/{conversation_id}/token-limit",
        json={"token_limit": 1},
    ).status_code == 200
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={
        "email": "quota@example.com",
        "password": "correct-horse-battery",
    })

    model = client.app.state.model
    before = len(model.calls)
    response = client.post(
        f"/api/conversations/{conversation_id}/messages/stream",
        json={"content": "不会发送"},
    )

    assert response.status_code == 200
    assert "conversation_quota_exhausted" in response.text
    assert len(model.calls) == before
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_chat_stream.py::test_quota_exhaustion_prevents_upstream_call -v`

Expected: FAIL because the model call still occurs.

- [ ] **Step 3: Reserve before each model call**

Before calling the gateway, estimate prompt tokens with the shared estimator and add configured `output_token_reserve`. Pass the sum to `reserve_tokens`. Convert `QuotaExceeded` into an SSE `error` event with code `conversation_quota_exhausted`.

Add `PATCH /api/admin/conversations/{conversation_id}/token-limit` with an admin dependency, positive integer validation, and audit action `conversation_quota_overridden`. The endpoint updates only the target conversation and returns its usage summary.

- [ ] **Step 4: Settle after the stream**

Use provider usage when available. Otherwise use the reserved estimate and mark it estimated. Settle in `finally`, including stopped, disconnected and failed streams. Use `purpose="chat"` or `purpose="regenerate"`.

- [ ] **Step 5: Run chat tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_chat_stream.py backend/tests/test_token_quota.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/api/messages.py backend/app/services/chat.py backend/app/api/admin.py backend/app/schemas/admin.py backend/tests/test_chat_stream.py frontend/src/types/api.ts
git commit -m "feat: enforce per-conversation token quotas"
```

### Task 5: Add rolling conversation memory

**Files:**
- Create: `backend/app/models/conversation_memory.py`
- Create: `backend/app/services/memory.py`
- Create: `backend/alembic/versions/0006_conversation_memory.py`
- Create: `backend/tests/test_memory.py`
- Modify: `backend/app/services/chat.py`
- Modify: `backend/app/api/messages.py`
- Modify: `backend/app/worker/tasks.py`
- Modify: `backend/app/models/conversation.py`
- Modify: `backend/app/models/__init__.py`

**Interfaces:**
- Produces: `estimate_tokens(text: str) -> int`.
- Produces: `build_agent_messages(summary, recent_messages, current_message, system_prompt, max_context_tokens) -> list[dict[str, object]]`.
- Produces: `compact_conversation(session, gateway, conversation_id, settings) -> ConversationMemory`.
- Produces ARQ function `summarize_conversation(ctx, conversation_id: str)`.

- [ ] **Step 1: Write failing memory selection tests**

```python
# backend/tests/test_memory.py
from app.services.memory import build_agent_messages, estimate_tokens


def test_recent_turns_are_kept_before_older_summary():
    summary = "旧摘要"
    recent = [
        {"role": "user", "content": "最近问题"},
        {"role": "assistant", "content": "最近回答"},
    ]
    messages = build_agent_messages(
        summary=summary,
        recent_messages=recent,
        current_message={"role": "user", "content": "当前问题"},
        system_prompt="系统",
        max_context_tokens=200,
    )

    assert messages[0] == {"role": "system", "content": "系统"}
    assert messages[-1]["content"] == "当前问题"
    assert any("最近回答" in str(item["content"]) for item in messages)
    assert estimate_tokens("你好 hello") > 0
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_memory.py -v`

Expected: FAIL because `app.services.memory` does not exist.

- [ ] **Step 3: Add the memory model and estimator**

Create `conversation_memories` with one row per conversation, `summary`, `summarized_through_message_id`, `summary_tokens`, `revision`, `last_attempt_at`, and `last_error`.

Use a conservative estimator:

```python
def estimate_tokens(text: str) -> int:
    ascii_chars = sum(1 for char in text if ord(char) < 128)
    non_ascii_chars = len(text) - ascii_chars
    return max(1, math.ceil(ascii_chars / 4 + non_ascii_chars * 0.75))
```

- [ ] **Step 4: Implement context selection and compaction**

Keep recent complete turns in reverse chronological selection until the recent budget is exhausted, then restore chronological order. Add the summary only if budget remains. Never omit the current user message.

Compaction loads completed turns after `summarized_through_message_id`, combines them with the old summary, reserves quota, calls `4.1flash`, settles `purpose="memory_summary"`, and commits the new summary only on success.

- [ ] **Step 5: Integrate memory into message generation**

At request start, if unsummarized recent content exceeds the recent budget, call `compact_conversation` under Redis key `conversation-memory-lock:{id}`. Use `build_agent_messages` instead of the old character-budget builder. Pass the existing retrieval and visual prompt blocks into `system_prompt` before budget allocation, so those blocks count against the model context and are trimmed at the documented priority. Emit `memory_status` in SSE when old context could not be loaded.

After a successful assistant response, enqueue `summarize_conversation`.

- [ ] **Step 6: Run memory and chat tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_memory.py backend/tests/test_chat_stream.py -v`

Expected: PASS.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/models/conversation_memory.py backend/app/services/memory.py backend/alembic/versions/0006_conversation_memory.py backend/tests/test_memory.py backend/app/services/chat.py backend/app/api/messages.py backend/app/worker/tasks.py backend/app/models/conversation.py backend/app/models/__init__.py
git commit -m "feat: add rolling conversation memory"
```

### Task 6: Add model, settings, usage APIs and frontend views

**Files:**
- Create: `backend/app/schemas/model_admin.py`
- Create: `backend/app/api/admin_model.py`
- Create: `backend/app/api/admin_usage.py`
- Create: `backend/tests/test_admin_model.py`
- Create: `frontend/src/views/AdminModelView.vue`
- Create: `frontend/src/views/AdminUsageView.vue`
- Create: `frontend/src/views/AdminSettingsView.vue`
- Create: `frontend/src/components/ConversationQuota.vue`
- Create: `frontend/src/stores/adminModel.ts`
- Create: `frontend/src/stores/adminUsage.ts`
- Create: `frontend/tests/token-usage.spec.ts`
- Create: `frontend/e2e/admin-model-usage.spec.ts`
- Modify: `backend/app/api/router.py`
- Modify: `frontend/src/layouts/AdminLayout.vue`
- Modify: `frontend/src/router/index.ts`
- Modify: `frontend/src/stores/chat.ts`
- Modify: `frontend/src/views/ChatView.vue`

**Interfaces:**
- Produces: `GET/PUT /api/admin/model`, `POST /api/admin/model/test`.
- Produces: `GET /api/admin/usage/summary`, `/usage/events`, `/conversations/{id}/usage`.
- Produces: `GET/PUT /api/admin/settings`.
- Produces Vue routes `/admin/model`, `/admin/usage`, `/admin/settings`.

- [ ] **Step 1: Write the failing API masking test**

```python
# backend/tests/test_admin_model.py
def test_model_config_never_returns_plaintext_key(client):
    client.post("/api/auth/login", json={
        "email": "root@example.com",
        "password": "correct-horse-battery",
    })
    saved = client.put("/api/admin/model", json={
        "base_url": "https://model.example/v1",
        "api_key": "sk-live-secret",
        "context_token_limit": 32000,
    })
    assert saved.status_code == 200
    assert saved.json()["model_name"] == "4.1flash"
    assert "sk-live-secret" not in saved.text

    loaded = client.get("/api/admin/model")
    assert loaded.status_code == 200
    assert "sk-live-secret" not in loaded.text
    assert loaded.json()["api_key_hint"].endswith("cret")
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_admin_model.py::test_model_config_never_returns_plaintext_key -v`

Expected: FAIL because the admin model API does not exist.

- [ ] **Step 3: Implement the admin APIs**

`PUT /api/admin/model` encrypts the key, rejects any model name other than `4.1flash`, and records `model_config_updated`. `POST /api/admin/model/test` records `model_connection_tested`. `GET` returns only `base_url`, `model_name`, `context_token_limit`, `api_key_hint`, and `last_test_status`.

Usage summary groups events by user, Agent, purpose and day. Events are cursor-paginated and exclude provider payload internals.

`PATCH /api/admin/conversations/{id}/token-limit` accepts any positive integer, including values below current consumption. Lowering below consumption does not delete usage or create a negative remaining value; it blocks subsequent calls and records `conversation_quota_overridden`. Settings changes record `usage_settings_updated`.

- [ ] **Step 4: Add admin frontend views**

`AdminModelView` has Provider URL, masked API Key, context limit and test button; it has no model selector. `AdminUsageView` shows totals, daily bars and filterable event rows. `AdminSettingsView` edits default quota, recent budget, summary budget, output reserve and warning threshold.

`ConversationQuota` displays used, limit and remaining values and warns above 80 percent.

The Admin Usage conversation drilldown includes a “单会话额度” form that calls `PATCH /api/admin/conversations/{id}/token-limit`; values below current use remain saved and make the conversation blocked until the quota is raised.

- [ ] **Step 5: Run frontend tests**

Run:

```powershell
npm test --prefix frontend -- --run frontend/tests/token-usage.spec.ts
npm run typecheck --prefix frontend
```

Expected: PASS and exit code 0.

- [ ] **Step 6: Run phase gate**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -v
npm test --prefix frontend
npm run build --prefix frontend
```

Expected: all commands pass.

- [ ] **Step 7: Commit**

```powershell
git add backend/app/schemas/model_admin.py backend/app/api/admin_model.py backend/app/api/admin_usage.py frontend/src/views/AdminModelView.vue frontend/src/views/AdminUsageView.vue frontend/src/views/AdminSettingsView.vue frontend/src/components/ConversationQuota.vue frontend/src/stores/adminModel.ts frontend/src/stores/adminUsage.ts frontend/tests/token-usage.spec.ts frontend/e2e/admin-model-usage.spec.ts backend/app/api/router.py frontend/src/layouts/AdminLayout.vue frontend/src/router/index.ts frontend/src/stores/chat.ts frontend/src/views/ChatView.vue
git commit -m "feat: add model, usage and memory administration"
```
