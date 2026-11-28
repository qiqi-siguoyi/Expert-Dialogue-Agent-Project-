# XIAOWEI Admin Identity Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the XIAOWEI identity state machine, safe administrator bootstrap, registration approval, user administration, audit logging, brand foundation and admin shell.

**Architecture:** Extend the existing `users` table and FastAPI dependencies, then add focused identity/admin services and APIs. The Vue application gains a guarded `/admin` shell and a registration status/reapplication flow; all authorization remains server-side.

**Tech Stack:** FastAPI, SQLAlchemy 2, Alembic, Pydantic, Vue 3, Pinia, Vue Router, Vitest, Playwright.

**Spec:** `docs/superpowers/specs/2026-11-29-admin-and-agent-platform-design.md`

## Global Constraints

- Product name is `XIAOWEI`; the default Agent is named `琦琦`.
- Roles are exactly `user` and `admin`.
- User states are exactly `pending`, `active`, `rejected` and `disabled`.
- Registration never issues a session before approval.
- Only an explicit bootstrap configuration or CLI may create the first administrator.
- All admin API authorization is enforced in FastAPI, never only in Vue.
- Use the fairy-tale grassland visual palette in light and dark themes.
- Preserve existing conversation and attachment behavior.
- Run the named test before implementation and verify it fails for the intended missing behavior.

## File Structure

**Backend create**

- `backend/app/models/admin_audit_log.py`
- `backend/app/schemas/admin.py`
- `backend/app/services/bootstrap.py`
- `backend/app/services/admin_users.py`
- `backend/app/api/admin.py`
- `backend/app/cli.py`
- `backend/alembic/versions/0003_identity_admin.py`
- `backend/tests/test_user_status.py`
- `backend/tests/test_admin_users.py`
- `backend/tests/helpers.py`

**Backend modify**

- `backend/app/models/user.py`
- `backend/app/models/__init__.py`
- `backend/app/schemas/auth.py`
- `backend/app/services/auth.py`
- `backend/app/api/auth.py`
- `backend/app/api/deps.py`
- `backend/app/api/router.py`
- `backend/app/core/config.py`
- `backend/app/main.py`
- `backend/tests/conftest.py`
- `backend/tests/test_auth.py`

**Frontend create**

- `frontend/src/components/SceneryBackdrop.vue`
- `frontend/src/layouts/AdminLayout.vue`
- `frontend/src/views/AdminDashboardView.vue`
- `frontend/src/views/AdminUsersView.vue`
- `frontend/src/views/AdminAuditView.vue`
- `frontend/src/views/RegistrationStatusView.vue`
- `frontend/src/stores/adminUsers.ts`
- `frontend/src/stores/adminAudit.ts`
- `frontend/tests/admin-users.spec.ts`
- `frontend/e2e/admin-identity.spec.ts`
- `frontend/e2e/visual-scenery.spec.ts`

**Frontend modify**

- `frontend/src/services/api.ts`
- `frontend/src/types/api.ts`
- `frontend/src/stores/auth.ts`
- `frontend/src/router/index.ts`
- `frontend/src/views/AuthView.vue`
- `frontend/src/views/ChatView.vue`
- `frontend/src/components/AppSidebar.vue`
- `frontend/src/styles/main.css`
- `frontend/index.html`
- `frontend/tests/api.spec.ts`
- `frontend/tests/theme.spec.ts`

---

### Task 1: Add user roles, status and active-user enforcement

**Files:**
- Modify: `backend/app/models/user.py`
- Modify: `backend/app/schemas/auth.py`
- Modify: `backend/app/api/deps.py`
- Modify: `frontend/src/types/api.ts`
- Create: `backend/alembic/versions/0003_identity_admin.py`
- Create: `backend/tests/test_user_status.py`

**Interfaces:**
- Consumes: existing `User`, `decode_session`, `session_redis_key`.
- Produces: `User.role: str`, `User.status: str`, `User.status_reason: str | None`, `User.reviewed_by_id: UUID | None`, `User.reviewed_at: datetime | None`, `User.last_login_at: datetime | None`.

- [ ] **Step 1: Write the failing disabled-user test**

```python
# backend/tests/test_user_status.py
import pytest

from app.core.security import issue_session
from app.models import User


@pytest.mark.asyncio
async def test_disabled_user_is_rejected(rag_app, rag_client):
    async with rag_app.state.sessionmaker() as session:
        user = User(
            email="disabled@example.com",
            display_name="Disabled",
            password_hash="not-used",
            role="user",
            status="disabled",
            status_reason="管理员封禁",
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

    token, _ = await issue_session(
        rag_app.state.redis,
        user.id,
        rag_app.state.settings,
    )
    response = await rag_client.get(
        "/api/auth/me",
        cookies={rag_app.state.settings.session_cookie_name: token},
    )

    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "account_disabled"
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_user_status.py::test_disabled_user_is_rejected -v`

Expected: FAIL because `User` does not accept `role`/`status`.

- [ ] **Step 3: Add model fields and status enforcement**

```python
# backend/app/models/user.py
role: Mapped[str] = mapped_column(String(16), default="user", nullable=False)
status: Mapped[str] = mapped_column(String(16), default="active", nullable=False)
status_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
reviewed_by_id: Mapped[uuid.UUID | None] = mapped_column(
    Uuid(as_uuid=True),
    ForeignKey("users.id", ondelete="SET NULL"),
    nullable=True,
)
reviewed_at: Mapped[datetime | None] = mapped_column(TimestampDateTime, nullable=True)
last_login_at: Mapped[datetime | None] = mapped_column(TimestampDateTime, nullable=True)
```

```python
# backend/app/api/deps.py
if user.status != "active":
    code = {
        "pending": "registration_pending",
        "rejected": "registration_rejected",
        "disabled": "account_disabled",
    }.get(user.status, "account_unavailable")
    raise HTTPException(
        status_code=403,
        detail={
            "code": code,
            "status": user.status,
            "reason": user.status_reason,
        },
    )
```

Add `role` and `status` to `UserRead` and the frontend `User` type.

- [ ] **Step 4: Add the migration**

```python
# backend/alembic/versions/0003_identity_admin.py
revision = "0003_identity_admin"
down_revision = "0002_timestamp_precision"


def upgrade() -> None:
    op.add_column("users", sa.Column("role", sa.String(16), nullable=False, server_default="user"))
    op.add_column("users", sa.Column("status", sa.String(16), nullable=False, server_default="active"))
    op.add_column("users", sa.Column("status_reason", sa.Text(), nullable=True))
    op.add_column("users", sa.Column("reviewed_by_id", sa.Uuid(), nullable=True))
    op.add_column("users", sa.Column("reviewed_at", sa.DateTime(), nullable=True))
    op.add_column("users", sa.Column("last_login_at", sa.DateTime(), nullable=True))
    op.create_foreign_key(
        "fk_users_reviewed_by_id",
        "users",
        "users",
        ["reviewed_by_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("fk_users_reviewed_by_id", "users", type_="foreignkey")
    op.drop_column("users", "last_login_at")
    op.drop_column("users", "reviewed_at")
    op.drop_column("users", "reviewed_by_id")
    op.drop_column("users", "status_reason")
    op.drop_column("users", "status")
    op.drop_column("users", "role")
```

- [ ] **Step 5: Run the test and the existing auth tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_user_status.py backend/tests/test_auth.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/models/user.py backend/app/schemas/auth.py backend/app/api/deps.py frontend/src/types/api.ts backend/alembic/versions/0003_identity_admin.py backend/tests/test_user_status.py
git commit -m "feat: add user role and status foundation"
```

### Task 2: Add safe administrator bootstrap

**Files:**
- Create: `backend/app/services/bootstrap.py`
- Create: `backend/app/cli.py`
- Modify: `backend/app/core/config.py`
- Modify: `backend/app/main.py`
- Modify: `.env.example`
- Modify: `README.md`
- Create: `backend/tests/test_bootstrap.py`

**Interfaces:**

- Consumes: `hash_password(User)` from `app.core.security`.
- Produces: `async def ensure_bootstrap_admin(session, settings: Settings) -> User | None`.
- Produces CLI: `python -m app.cli create-admin --email EMAIL --display-name NAME --password PASSWORD`.

- [ ] **Step 1: Write the failing idempotency test**

```python
# backend/tests/test_bootstrap.py
import pytest
from sqlalchemy import func, select

from app.core.config import Settings
from app.models import User
from app.services.bootstrap import ensure_bootstrap_admin


@pytest.mark.asyncio
async def test_bootstrap_creates_one_admin_and_does_not_overwrite(isolated_sessionmaker):
    settings = Settings(
        environment="test",
        bootstrap_admin_email="root@example.com",
        bootstrap_admin_password="correct-horse-battery",
        bootstrap_admin_display_name="Root",
    )
    async with isolated_sessionmaker() as session:
        first = await ensure_bootstrap_admin(session, settings)
        second = await ensure_bootstrap_admin(session, settings)
        count = await session.scalar(
            select(func.count()).select_from(User).where(User.role == "admin")
        )

    assert first is not None
    assert second is None
    assert count == 1
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_bootstrap.py -v`

Expected: FAIL because `app.services.bootstrap` does not exist.

- [ ] **Step 3: Implement bootstrap and settings**

```python
# backend/app/services/bootstrap.py
async def ensure_bootstrap_admin(session: AsyncSession, settings: Settings) -> User | None:
    admin_exists = await session.scalar(
        select(User.id).where(User.role == "admin").limit(1)
    )
    if admin_exists is not None or not settings.bootstrap_admin_email:
        return None

    email = settings.bootstrap_admin_email.strip().lower()
    existing = await session.scalar(select(User).where(User.email == email))
    if existing is not None:
        raise RuntimeError(
            "BOOTSTRAP_ADMIN_EMAIL belongs to a non-admin user; refusing to elevate it"
        )

    user = User(
        email=email,
        display_name=settings.bootstrap_admin_display_name.strip(),
        password_hash=hash_password(settings.bootstrap_admin_password),
        role="admin",
        status="active",
    )
    session.add(user)
    await session.commit()
    await session.refresh(user)
    return user
```

Add matching `bootstrap_admin_*` fields to `Settings`, call the service inside `create_app` lifespan after the sessionmaker state is assigned, and implement the CLI with `argparse`.

Add to `.env.example`:

```dotenv
BOOTSTRAP_ADMIN_EMAIL=admin@example.com
BOOTSTRAP_ADMIN_PASSWORD=replace-with-a-strong-initial-password
BOOTSTRAP_ADMIN_DISPLAY_NAME=Administrator
```

Document that these values are used only for first-administrator bootstrap and never overwrite an existing admin.

- [ ] **Step 4: Run bootstrap tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_bootstrap.py -v`

Expected: PASS.

- [ ] **Step 5: Commit**

```powershell
git add backend/app/services/bootstrap.py backend/app/cli.py backend/app/core/config.py backend/app/main.py backend/tests/test_bootstrap.py .env.example README.md
git commit -m "feat: bootstrap the first administrator safely"
```

### Task 3: Require approval for registration and support resubmission

**Files:**
- Modify: `backend/app/schemas/auth.py`
- Modify: `backend/app/services/auth.py`
- Modify: `backend/app/api/auth.py`
- Modify: `backend/tests/test_auth.py`
- Create: `frontend/src/views/RegistrationStatusView.vue`

**Interfaces:**
- Consumes: `User.status`, `verify_password`, `hash_password`.
- Produces: `ReapplyRequest(email, current_password, display_name, new_password)`.
- Produces: `POST /api/auth/reapply`.
- Produces login `403` detail object with `code`, `status`, `reason`.

- [ ] **Step 1: Write the failing registration/resubmission test**

```python
# backend/tests/test_auth.py
def test_registration_requires_approval_and_can_be_resubmitted(client):
    payload = {
        "email": "pending@example.com",
        "display_name": "Pending",
        "password": "correct-horse-battery",
    }
    registered = client.post("/api/auth/register", json=payload)
    assert registered.status_code == 201
    assert registered.json()["status"] == "pending"
    assert "astra_session" not in client.cookies
    assert "xiaowei_session" not in client.cookies

    refused = client.post(
        "/api/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
    )
    assert refused.status_code == 403
    assert refused.json()["detail"]["code"] == "registration_pending"
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_auth.py::test_registration_requires_approval_and_can_be_resubmitted -v`

Expected: FAIL because registration currently issues a session.

- [ ] **Step 3: Change registration and login**

Set `status="pending"` in `register_user`, remove `issue_session` and `_set_session_cookie` from the register endpoint, and have login verify the password before raising structured 403 errors for non-active states.

Implement `reapply_user` with this signature:

```python
async def reapply_user(
    session: AsyncSession,
    *,
    email: str,
    current_password: str,
    display_name: str,
    new_password: str | None,
) -> User:
    user = await authenticate_user(
        session,
        email=email,
        password=current_password,
    )
    if user.status != "rejected":
        raise HTTPException(status_code=409, detail="当前账号无需重新提交")
    user.display_name = display_name.strip()
    if new_password:
        user.password_hash = hash_password(new_password)
    user.status = "pending"
    user.status_reason = None
    await session.commit()
    await session.refresh(user)
    return user
```

Add `POST /api/auth/reapply` with the same registration rate-limit key family and no session cookie.

- [ ] **Step 4: Add the frontend status/reapplication form**

`RegistrationStatusView.vue` accepts the rejected user's email, current password, display name and optional new password, calls `/api/auth/reapply`, then displays “已重新提交，等待管理员审批”.

- [ ] **Step 5: Run auth tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_auth.py backend/tests/test_user_status.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/schemas/auth.py backend/app/services/auth.py backend/app/api/auth.py backend/tests/test_auth.py frontend/src/views/RegistrationStatusView.vue
git commit -m "feat: gate registration behind administrator approval"
```

### Task 4: Add administrator user APIs and audit logs

**Files:**
- Create: `backend/app/models/admin_audit_log.py`
- Create: `backend/app/schemas/admin.py`
- Create: `backend/app/services/admin_users.py`
- Create: `backend/app/api/admin.py`
- Modify: `backend/app/models/__init__.py`
- Modify: `backend/app/api/deps.py`
- Modify: `backend/app/api/router.py`
- Create: `backend/tests/test_admin_users.py`

**Interfaces:**
- Consumes: `current_user`, `User.status`.
- Produces: `current_admin(user: User = Depends(current_user)) -> User`.
- Produces: `GET /api/admin/users?status=&query=&cursor=&limit=`, `POST /api/admin/users/{id}/approve`, `/reject`, `/disable`, `/enable`.
- Produces: `GET /api/admin/audit-logs`.

- [ ] **Step 1: Write the failing admin approval/audit test**

```python
# backend/tests/test_admin_users.py
def test_admin_approves_rejects_and_disables_user(client):
    admin_login = client.post(
        "/api/auth/login",
        json={
            "email": "root@example.com",
            "password": "correct-horse-battery",
        },
    )
    assert admin_login.status_code == 200

    registered = client.post(
        "/api/auth/register",
        json={
            "email": "review@example.com",
            "display_name": "Review",
            "password": "correct-horse-battery",
        },
    ).json()

    approved = client.post(f"/api/admin/users/{registered['id']}/approve")
    assert approved.status_code == 200
    assert approved.json()["status"] == "active"

    disabled = client.post(f"/api/admin/users/{registered['id']}/disable")
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "disabled"

    logs = client.get("/api/admin/audit-logs").json()["items"]
    actions = {item["action"] for item in logs}
    assert {"user_approved", "user_disabled"}.issubset(actions)


def test_rejected_user_can_resubmit_updated_profile(client):
    client.post("/api/auth/login", json={
        "email": "root@example.com",
        "password": "correct-horse-battery",
    })
    user = client.post("/api/auth/register", json={
        "email": "retry@example.com",
        "display_name": "Old Name",
        "password": "correct-horse-battery",
    }).json()
    rejected = client.post(
        f"/api/admin/users/{user['id']}/reject",
        json={"reason": "资料不完整"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    client.cookies.clear()
    resubmitted = client.post("/api/auth/reapply", json={
        "email": "retry@example.com",
        "current_password": "correct-horse-battery",
        "display_name": "New Name",
        "new_password": "correct-horse-battery-new",
    })
    assert resubmitted.status_code == 200
    assert resubmitted.json()["status"] == "pending"
    assert resubmitted.json()["display_name"] == "New Name"


def test_last_admin_cannot_disable_self(client):
    login = client.post("/api/auth/login", json={
        "email": "root@example.com",
        "password": "correct-horse-battery",
    }).json()
    response = client.post(f"/api/admin/users/{login['id']}/disable")
    assert response.status_code == 409
```

Update `test_settings` in `conftest.py` to set:

```python
bootstrap_admin_email="root@example.com",
bootstrap_admin_password="correct-horse-battery",
bootstrap_admin_display_name="Root",
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_admin_users.py -v`

Expected: FAIL with `404` because `/api/admin/users/...` does not exist.

- [ ] **Step 3: Implement `current_admin` and audit storage**

```python
async def current_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="需要管理员权限")
    return user
```

`AdminAuditLog` stores `actor_id`, `action`, `target_type`, `target_id`, `change_summary` JSON, `source_ip` and timestamps.

Implement a helper:

```python
def record_admin_action(
    session: AsyncSession,
    *,
    actor: User,
    action: str,
    target_type: str,
    target_id: uuid.UUID,
    change_summary: dict,
    source_ip: str | None,
) -> None:
    session.add(
        AdminAuditLog(
            actor_id=actor.id,
            action=action,
            target_type=target_type,
            target_id=target_id,
            change_summary=change_summary,
            source_ip=source_ip,
        )
    )
```

- [ ] **Step 4: Implement admin user state transitions**

The service must allow only:

- `pending -> active`
- `pending -> rejected`
- `active -> disabled`
- `disabled -> active`

Reject self-disable and reject disabling the last active administrator. Each action and commit must add exactly one audit row in the same transaction.

Add the shared test helper used by later plans:

```python
# backend/tests/helpers.py
def register_and_approve_user(client, email: str, display_name: str = "User"):
    client.post("/api/auth/login", json={
        "email": "root@example.com",
        "password": "correct-horse-battery",
    })
    registered = client.post("/api/auth/register", json={
        "email": email,
        "display_name": display_name,
        "password": "correct-horse-battery",
    })
    client.post(f"/api/admin/users/{registered.json()['id']}/approve")
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={
        "email": email,
        "password": "correct-horse-battery",
    })
    return registered.json()
```

- [ ] **Step 5: Run admin tests**

Run: `.\.venv\Scripts\python.exe -m pytest backend/tests/test_admin_users.py backend/tests/test_auth.py -v`

Expected: PASS.

- [ ] **Step 6: Commit**

```powershell
git add backend/app/models/admin_audit_log.py backend/app/schemas/admin.py backend/app/services/admin_users.py backend/app/api/admin.py backend/app/models/__init__.py backend/app/api/deps.py backend/app/api/router.py backend/tests/conftest.py backend/tests/test_admin_users.py backend/tests/helpers.py
git commit -m "feat: add user approval and audit APIs"
```

### Task 5: Apply XIAOWEI branding and the grassland visual foundation

**Files:**
- Create: `frontend/src/components/SceneryBackdrop.vue`
- Modify: `frontend/src/styles/main.css`
- Modify: `frontend/src/views/AuthView.vue`
- Modify: `frontend/src/views/ChatView.vue`
- Modify: `frontend/src/components/AppSidebar.vue`
- Modify: `frontend/index.html`
- Modify: `frontend/src/stores/theme.ts`
- Modify: `frontend/tests/theme.spec.ts`
- Modify: `backend/app/core/config.py`
- Modify: `backend/tests/test_auth.py`
- Modify: `README.md`

**Interfaces:**
- Produces: `<SceneryBackdrop variant="auth|chat|admin" />`.
- Produces CSS variables `--meadow`, `--meadow-deep`, `--sky`, `--sun`, `--blossom`, `--cream`.

- [ ] **Step 1: Update the failing theme test**

```typescript
// frontend/tests/theme.spec.ts
it("persists the XIAOWEI theme", () => {
  const store = useThemeStore();
  store.setTheme("dark");
  expect(document.documentElement.dataset.theme).toBe("dark");
  expect(localStorage.getItem("xiaowei-theme")).toBe("dark");
});
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `npm test --prefix frontend -- --run frontend/tests/theme.spec.ts`

Expected: FAIL because the old storage key is still used.

- [ ] **Step 3: Add the scenery component**

```vue
<!-- frontend/src/components/SceneryBackdrop.vue -->
<script setup lang="ts">
defineProps<{ variant: "auth" | "chat" | "admin" }>();
</script>

<template>
  <div class="scenery-backdrop" :class="`scenery-backdrop--${variant}`" aria-hidden="true">
    <span class="scenery-sun"></span>
    <span class="scenery-cloud scenery-cloud--one"></span>
    <span class="scenery-cloud scenery-cloud--two"></span>
    <span class="scenery-hill scenery-hill--far"></span>
    <span class="scenery-hill scenery-hill--near"></span>
    <span class="scenery-meadow"></span>
    <span class="scenery-flower scenery-flower--one"></span>
    <span class="scenery-flower scenery-flower--two"></span>
    <span class="scenery-stream"></span>
  </div>
</template>
```

Use absolute positioning with `pointer-events: none`, low-opacity layered gradients for hills/meadow/stream, and a lower opacity for `chat`/`admin` variants. Add `prefers-reduced-motion` handling for the slow cloud and grass animations.

Render `SceneryBackdrop` behind `AuthView`, `ChatView` and `AdminLayout`; each page must layer opaque or near-opaque content surfaces over the scenery.

- [ ] **Step 4: Replace visible brand strings and palette tokens**

Set `Settings.app_name = "XIAOWEI"` and `session_cookie_name = "xiaowei_session"`, updating auth tests accordingly. Use `XIAOWEI` in `index.html`, `AuthView.vue`, `ChatView.vue`, `AppSidebar.vue`, browser metadata, the theme storage key and the sidebar-collapsed storage key. Replace blue accent tokens with the approved leaf-green/cream/sky palette while preserving AA contrast.

- [ ] **Step 5: Run frontend tests and build**

Run:

```powershell
npm test --prefix frontend
npm run typecheck --prefix frontend
npm run build --prefix frontend
```

Expected: all commands exit 0.

Add `frontend/e2e/visual-scenery.spec.ts`:

```typescript
import { expect, test } from "@playwright/test";

for (const theme of ["light", "dark"] as const) {
  test(`XIAOWEI auth scenery renders in ${theme}`, async ({ page }) => {
    await page.goto("/login");
    await page.evaluate((value) => {
      document.documentElement.dataset.theme = value;
    }, theme);
    await expect(page.getByRole("heading", { name: "欢迎回来" })).toBeVisible();
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth > document.documentElement.clientWidth,
    );
    expect(overflow).toBe(false);
    await page.screenshot({
      path: `../docs/screenshots/xiaowei-auth-${theme}.png`,
      fullPage: true,
    });
  });
}
```

Run the scenario after starting the Compose stack:

Run: `npm run test:e2e --prefix frontend -- --grep XIAOWEI`

Expected: both themes render without horizontal overflow, and screenshots can be visually inspected.

- [ ] **Step 6: Commit**

```powershell
git add frontend/src/components/SceneryBackdrop.vue frontend/src/styles/main.css frontend/src/views/AuthView.vue frontend/src/views/ChatView.vue frontend/src/components/AppSidebar.vue frontend/index.html frontend/src/stores/theme.ts frontend/tests/theme.spec.ts frontend/e2e/visual-scenery.spec.ts backend/app/core/config.py backend/tests/test_auth.py README.md docs/screenshots/xiaowei-auth-light.png docs/screenshots/xiaowei-auth-dark.png
git commit -m "feat: apply the XIAOWEI grassland visual foundation"
```

### Task 6: Add admin routing, user management UI and end-to-end approval flow

**Files:**
- Create: `frontend/src/layouts/AdminLayout.vue`
- Create: `frontend/src/views/AdminDashboardView.vue`
- Create: `frontend/src/views/AdminUsersView.vue`
- Create: `frontend/src/views/AdminAuditView.vue`
- Create: `frontend/src/stores/adminUsers.ts`
- Create: `frontend/src/stores/adminAudit.ts`
- Create: `frontend/tests/admin-users.spec.ts`
- Create: `frontend/e2e/admin-identity.spec.ts`
- Modify: `frontend/src/router/index.ts`
- Modify: `frontend/src/services/api.ts`
- Modify: `frontend/src/types/api.ts`

**Interfaces:**
- Consumes: admin APIs from Task 4 and `User.role`.
- Produces routes `/admin`, `/admin/users` and `/admin/audit`.
- Produces: `useAdminUsersStore().load()`, `.approve(id)`, `.reject(id, reason)`, `.disable(id)`, `.enable(id)`.
- Produces: `ApiError.code?: string` and `ApiError.detailStatus?: string`.

- [ ] **Step 1: Write the failing admin store test**

```typescript
// frontend/tests/admin-users.spec.ts
import { createPinia, setActivePinia } from "pinia";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { useAdminUsersStore } from "../src/stores/adminUsers";

describe("admin users store", () => {
  beforeEach(() => setActivePinia(createPinia()));

  it("replaces an approved user in the visible list", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(
      new Response(JSON.stringify({
        id: "u1", email: "u@example.com", display_name: "U",
        role: "user", status: "active", status_reason: null,
        created_at: "2026-01-01T00:00:00", last_login_at: null,
      }), { status: 200, headers: { "Content-Type": "application/json" } }),
    ));
    const store = useAdminUsersStore();
    store.items = [{
      id: "u1", email: "u@example.com", display_name: "U",
      role: "user", status: "pending", status_reason: null,
      created_at: "2026-01-01T00:00:00", last_login_at: null,
    }];
    await store.approve("u1");
    expect(store.items[0].status).toBe("active");
  });
});
```

- [ ] **Step 2: Run the test and verify it fails**

Run: `npm test --prefix frontend -- --run frontend/tests/admin-users.spec.ts`

Expected: FAIL because `adminUsers.ts` does not exist.

- [ ] **Step 3: Implement structured API errors and the store**

Parse FastAPI detail objects as well as strings:

```typescript
export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
    public readonly code?: string,
    public readonly detailStatus?: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const detail = body.detail;
const message = typeof detail === "string" ? detail : detail?.message ?? "请求失败，请稍后重试";
const code = typeof detail === "object" ? detail?.code : undefined;
throw new ApiError(message, response.status, code, typeof detail === "object" ? detail?.status : undefined);
```

The admin store uses `/api/admin/users?status=...&query=...` and replaces the returned user after each mutation.

- [ ] **Step 4: Build the admin layout and user page**

`AdminLayout.vue` provides grassland-backed header, desktop sidebar, mobile navigation and links for the pages implemented by later phases. Disabled future links remain text labels rather than broken links until their views exist.

`AdminDashboardView.vue` shows pending registrations and active-user counts from `/api/admin/users`.

`AdminUsersView.vue` provides status tabs, search, pagination, approve/reject/disable/enable actions, rejection reason dialog and audit-friendly confirmation copy.

`AdminAuditView.vue` loads `/api/admin/audit-logs`, shows actor, action, target, time and redacted change summary, and supports action filtering.

- [ ] **Step 5: Add the admin router guard**

```typescript
{
  path: "/admin/users",
  name: "admin-users",
  component: AdminUsersView,
  meta: { requiresAdmin: true },
},
{
  path: "/admin/registrations",
  name: "admin-registrations",
  component: AdminUsersView,
  meta: { requiresAdmin: true, initialStatus: "pending" },
},
{
  path: "/admin",
  name: "admin-dashboard",
  component: AdminDashboardView,
  meta: { requiresAdmin: true },
},
{
  path: "/admin/audit",
  name: "admin-audit",
  component: AdminAuditView,
  meta: { requiresAdmin: true },
},
{
  path: "/registration-status",
  name: "registration-status",
  component: RegistrationStatusView,
  meta: { public: true },
},
```

In `router.beforeEach`, allow routes with `meta.public`, redirect authenticated non-admin users away from `requiresAdmin` routes to `/`, and redirect unauthenticated users to `/login`. `AuthView` shows a “查看申请状态并重新提交” link when login returns `registration_rejected`.

`AdminUsersView` reads `route.meta.initialStatus` when mounted so `/admin/registrations` opens directly on pending approvals while `/admin/users` opens all statuses.

- [ ] **Step 6: Add the Playwright approval flow**

```typescript
// frontend/e2e/admin-identity.spec.ts
test("admin approves a pending registration", async ({ page, request }) => {
  const registered = await request.post("/api/auth/register", {
    data: {
      email: "pending@example.com",
      display_name: "Pending",
      password: "correct-horse-battery",
    },
  });
  expect(registered.ok()).toBeTruthy();

  await page.goto("/login");
  await page.getByLabel("邮箱").fill("root@example.com");
  await page.getByLabel("密码").fill("correct-horse-battery");
  await page.getByRole("button", { name: "登录" }).click();
  await page.goto("/admin/users");
  await page.getByText("pending@example.com").waitFor();
  await page.getByRole("button", { name: "批准" }).click();
  await expect(page.getByText("已启用")).toBeVisible();
});
```

- [ ] **Step 7: Run the phase gate**

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -v
npm test --prefix frontend
npm run typecheck --prefix frontend
npm run build --prefix frontend
```

Expected: all commands pass.

- [ ] **Step 8: Commit**

```powershell
git add frontend/src/layouts/AdminLayout.vue frontend/src/views/AdminDashboardView.vue frontend/src/views/AdminUsersView.vue frontend/src/views/AdminAuditView.vue frontend/src/views/RegistrationStatusView.vue frontend/src/stores/adminUsers.ts frontend/src/stores/adminAudit.ts frontend/tests/admin-users.spec.ts frontend/e2e/admin-identity.spec.ts frontend/src/router/index.ts frontend/src/services/api.ts frontend/src/types/api.ts
git commit -m "feat: add administrator user management"
```
