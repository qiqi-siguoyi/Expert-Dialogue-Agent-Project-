# Conversational Agent Web Application Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Dockerized, multi-user conversational Agent Web application with DeepSeek streaming chat, persistent history, document ingestion, document-grounded answers, and a polished DeepSeek-style Vue interface.

**Architecture:** A Vue 3 SPA talks to a modular FastAPI service through JSON and SSE. MySQL is the source of truth, MinIO stores the original files, Redis owns login-session allowlisting, cancellation, caching, and the ARQ queue; a separate ARQ worker extracts and chunks documents while the API remains responsive.

**Tech Stack:** Vue 3, TypeScript, Vite, Pinia, Vue Router, FastAPI, SQLAlchemy 2 async, Alembic, MySQL 8, Redis 7, MinIO, ARQ, Docker Compose, Playwright, pytest

**Spec:** `docs/superpowers/specs/2026-11-29-conversational-agent-design.md`

## Global Constraints

- Python 3.12 and Node.js 24 are the local verification runtime.
- The application stack is Vue 3, TypeScript, Vite, Pinia, Vue Router, FastAPI, SQLAlchemy 2, Alembic, MySQL 8, Redis 7, MinIO, ARQ, and Docker Compose.
- MySQL is the only business-data source of truth; Redis is never the source of truth for conversations or messages.
- MinIO buckets stay private. Downloads pass through FastAPI ownership checks.
- Resource access always verifies the current user's ownership, including conversations, messages, and attachments.
- JWT is delivered in an HttpOnly, SameSite=Lax cookie with a seven-day expiry and a matching Redis allowlist entry.
- Passwords use Argon2. The DeepSeek key is backend-only and never written to logs or sent to the browser.
- Uploads are limited to 20 MB by default. Documents are PDF, DOCX, TXT, and Markdown; common images are stored and previewed but are not sent for vision analysis.
- Document chunks are approximately 800 characters with approximately 120 characters of overlap.
- All timestamps are UTC and API responses use ISO 8601 strings.
- Markdown rendering disables raw HTML. User and model content must never execute scripts.
- Automated tests never call the real DeepSeek API.
- Every task ends with its own passing test command and a focused Git commit.
- Python commands run inside the repository `.venv`; frontend commands use `npm --prefix frontend`.

---

## File Structure

### Root

- `compose.yml`: production-like local stack with MySQL, Redis, MinIO, backend, worker, and frontend.
- `.env.example`: documented non-secret configuration defaults.
- `README.md`: setup, development, test, and troubleshooting instructions.
- `.gitignore`, `.editorconfig`, `.dockerignore`: repository hygiene.

### Backend

- `backend/pyproject.toml`: Python dependencies and pytest configuration.
- `backend/Dockerfile`: shared API/worker image definition.
- `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/*`: schema migrations.
- `backend/app/main.py`: application factory, resource lifespan, router registration.
- `backend/app/api/*.py`: thin HTTP/SSE endpoints.
- `backend/app/core/config.py`: typed environment configuration.
- `backend/app/core/database.py`: async engine/session factory and dependencies.
- `backend/app/core/security.py`: password hashing, JWT, Redis sessions, rate limiting.
- `backend/app/core/minio_storage.py`: private object-storage adapter.
- `backend/app/models/*.py`: SQLAlchemy persistence models.
- `backend/app/schemas/*.py`: request/response contracts.
- `backend/app/services/*.py`: ownership, auth, chat, RAG, document, and model behavior.
- `backend/app/worker/tasks.py`: ARQ settings and document-ingestion job.
- `backend/tests/*.py`: unit and API integration tests.

### Frontend

- `frontend/package.json`, `frontend/vite.config.ts`, `frontend/tsconfig*.json`: frontend toolchain.
- `frontend/src/main.ts`, `App.vue`, `router/index.ts`, `stores/*.ts`: bootstrap, routes, and state.
- `frontend/src/services/api.ts`, `services/stream.ts`: typed REST and SSE clients.
- `frontend/src/views/*.vue`: authentication and chat screens.
- `frontend/src/components/*.vue`: sidebar, composer, messages, Markdown, attachments, dialogs, theme.
- `frontend/src/styles/main.css`: visual system and responsive behavior.
- `frontend/tests/*.spec.ts`: focused Vitest tests.
- `frontend/e2e/*.spec.ts`, `playwright.config.ts`: browser acceptance tests.
- `frontend/nginx.conf`, `frontend/Dockerfile`: production SPA/API reverse proxy.

---

### Task 1: FastAPI Foundation and Health Contract

**Files:**
- Create: `.gitignore`
- Create: `.editorconfig`
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py`
- Create: `backend/app/core/__init__.py`
- Create: `backend/app/core/config.py`
- Create: `backend/app/core/database.py`
- Create: `backend/app/api/__init__.py`
- Create: `backend/app/api/health.py`
- Create: `backend/app/api/router.py`
- Create: `backend/app/main.py`
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/conftest.py`
- Test: `backend/tests/test_health.py`

**Interfaces:**
- Consumes: environment variables represented by `Settings`.
- Produces: `Settings`, `create_engine_and_sessionmaker(database_url: str)`, `create_app(settings: Settings | None = None, *, redis_client=None) -> FastAPI`, `GET /health/live`, and shared pytest fixtures `test_settings` and `client`.

- [ ] **Step 1: Write the failing health test**

```python
# backend/tests/test_health.py
def test_live_health_returns_ok(client):
    response = client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
```

```python
# backend/tests/conftest.py
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from fakeredis.aioredis import FakeRedis

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def test_settings(tmp_path) -> Settings:
    return Settings(
        environment="test",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
        redis_url="redis://unused:6379/0",
        session_secret="test-session-secret-at-least-32-bytes",
        auto_create_tables=True,
    )


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    fake_redis = FakeRedis(decode_responses=True)
    app = create_app(test_settings, redis_client=fake_redis)
    with TestClient(app) as test_client:
        yield test_client
```

- [ ] **Step 2: Run the test and verify failure**

Run: `python -m pytest backend/tests/test_health.py -v`

Expected: FAIL because `app.core.config.Settings` does not exist.

- [ ] **Step 3: Implement the dependency manifest and configuration**

```toml
# backend/pyproject.toml
[project]
name = "agent-web-backend"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
  "alembic>=1.14,<2",
  "aiomysql>=0.2.0,<1",
  "aiosqlite>=0.20,<1",
  "arq>=0.26,<1",
  "email-validator>=2.2,<3",
  "fastapi>=0.115,<1",
  "httpx>=0.28,<1",
  "jieba>=0.42.1,<1",
  "minio>=7.2,<8",
  "orjson>=3.10,<4",
  "pwdlib[argon2]>=0.3,<1",
  "pydantic-settings>=2.7,<3",
  "pypdf>=5.1,<6",
  "PyJWT>=2.10,<3",
  "python-docx>=1.1,<2",
  "python-multipart>=0.0.20,<1",
  "redis>=5.2,<6",
  "sqlalchemy>=2.0.36,<3",
  "uvicorn[standard]>=0.34,<1",
]

[project.optional-dependencies]
dev = [
  "fakeredis>=2.26,<3",
  "pytest>=8.3,<9",
  "pytest-asyncio>=0.25,<1",
  "reportlab>=4.2,<5",
]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
pythonpath = ["."]

[build-system]
requires = ["setuptools>=75"]
build-backend = "setuptools.build_meta"
```

Create the local environment and install the backend in editable development
mode before running Python checks:

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install --upgrade pip
.\.venv\Scripts\python -m pip install -e ".\backend[dev]"
```

```python
# backend/app/core/config.py
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Astra Chat"
    environment: str = "development"
    database_url: str = (
        "mysql+aiomysql://agent:agent_password@localhost:3306/agent"
    )
    redis_url: str = "redis://localhost:6379/0"
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "agent"
    minio_secret_key: str = "agent_password"
    minio_bucket: str = "agent-files"
    minio_secure: bool = False
    session_secret: str = Field(
        default="development-only-session-secret-change-me",
        min_length=32,
    )
    session_cookie_name: str = "astra_session"
    session_ttl_seconds: int = 60 * 60 * 24 * 7
    cookie_secure: bool = False
    cors_origins: str = "http://localhost:5173"
    max_upload_mb: int = 20
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-chat"
    deepseek_mock: bool = False
    auto_create_tables: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

```gitignore
# .gitignore
.env
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
node_modules/
dist/
playwright-report/
test-results/
*.db
screenshots/
```

```ini
# .editorconfig
root = true

[*]
charset = utf-8
end_of_line = lf
insert_final_newline = true
indent_style = space
indent_size = 2

[*.py]
indent_size = 4
```

```python
# backend/app/core/database.py
from collections.abc import AsyncIterator

from fastapi import Request
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def create_engine_and_sessionmaker(
    database_url: str,
) -> tuple[AsyncEngine, async_sessionmaker[AsyncSession]]:
    engine = create_async_engine(database_url, pool_pre_ping=True)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    return engine, sessionmaker


async def get_db(request: Request) -> AsyncIterator[AsyncSession]:
    async with request.app.state.sessionmaker() as session:
        yield session
```

- [ ] **Step 4: Implement the app factory and health endpoint**

```python
# backend/app/api/health.py
from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/live")
async def live() -> dict[str, str]:
    return {"status": "ok"}
```

```python
# backend/app/api/router.py
from fastapi import APIRouter

from app.api import health

api_router = APIRouter(prefix="/api")
root_health_router = APIRouter(prefix="/health")
root_health_router.include_router(health.router)
```

```python
# backend/app/main.py
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router, root_health_router
from app.core.config import Settings, get_settings
from app.core.database import create_engine_and_sessionmaker


def create_app(
    settings: Settings | None = None,
    *,
    redis_client: Any | None = None,
) -> FastAPI:
    app_settings = settings or get_settings()
    app_redis = redis_client

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        engine, sessionmaker = create_engine_and_sessionmaker(
            app_settings.database_url
        )
        app.state.settings = app_settings
        app.state.engine = engine
        app.state.sessionmaker = sessionmaker
        if app_redis is not None:
            app.state.redis = app_redis
        else:
            from redis.asyncio import from_url

            app.state.redis = from_url(
                app_settings.redis_url, decode_responses=True
            )
        if app_settings.auto_create_tables:
            from app.models.base import Base

            async with engine.begin() as connection:
                await connection.run_sync(Base.metadata.create_all)
        yield
        if redis_client is None:
            await app.state.redis.aclose()
        await engine.dispose()

    app = FastAPI(
        title=app_settings.app_name,
        version="0.1.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(root_health_router)
    app.include_router(api_router)
    return app


app = create_app()
```

```python
# backend/app/models/base.py
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
```

- [ ] **Step 5: Run tests and commit**

Run: `python -m pytest backend/tests/test_health.py -v`

Expected: PASS, 1 test.

```bash
git add .gitignore .editorconfig backend
git commit -m "feat: bootstrap FastAPI service and health check"
```

---

### Task 2: SQLAlchemy Domain Model and Initial Migration

**Files:**
- Create: `backend/app/models/user.py`
- Create: `backend/app/models/conversation.py`
- Create: `backend/app/models/message.py`
- Create: `backend/app/models/attachment.py`
- Create: `backend/app/models/document_chunk.py`
- Create: `backend/app/models/__init__.py`
- Create: `backend/alembic.ini`
- Create: `backend/alembic/env.py`
- Create: `backend/alembic/script.py.mako`
- Create: `backend/alembic/versions/0001_initial_schema.py`
- Modify: `backend/app/models/base.py`
- Test: `backend/tests/test_models.py`

**Interfaces:**
- Consumes: `Base`, `Settings.database_url`.
- Produces: `User`, `Conversation`, `Message`, `Attachment`, and `DocumentChunk` SQLAlchemy models with UUID IDs; all later services use these exact class names and relationship names `conversations`, `messages`, `attachments`, and `chunks`.

- [ ] **Step 1: Write the failing relationship test**

```python
# backend/tests/test_models.py
import pytest
from sqlalchemy import select

from app.models import Attachment, Conversation, DocumentChunk, Message, User


@pytest.mark.asyncio
async def test_conversation_cascades_messages_and_chunks(test_settings):
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
    from app.models.base import Base

    engine = create_async_engine(test_settings.database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    sessionmaker = async_sessionmaker(engine, expire_on_commit=False)
    async with sessionmaker() as session:
        user = User(
            email="model@example.com",
            display_name="Model Test",
            password_hash="hash",
        )
        conversation = Conversation(user=user, title="Cascade")
        message = Message(
            conversation=conversation,
            role="user",
            content="hello",
            status="completed",
        )
        attachment = Attachment(
            conversation=conversation,
            user=user,
            original_name="notes.txt",
            content_type="text/plain",
            size_bytes=5,
            object_key="private/notes.txt",
            kind="document",
            status="ready",
        )
        chunk = DocumentChunk(
            attachment=attachment,
            ordinal=0,
            content="hello notes",
            search_text="hello notes",
            char_count=11,
        )
        session.add_all([user, message, chunk])
        await session.commit()
        await session.delete(conversation)
        await session.commit()

        result = await session.scalar(select(Message.id))
        assert result is None
    await engine.dispose()
```

- [ ] **Step 2: Run the test and verify failure**

Run: `python -m pytest backend/tests/test_models.py -v`

Expected: FAIL because `app.models` does not exist.

- [ ] **Step 3: Implement UUID timestamps and models**

Use this shared base:

```python
# backend/app/models/base.py
import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, Uuid
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow, nullable=False
    )
```

Implement these columns and relationships:

```python
# backend/app/models/user.py
from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base


class User(Base):
    __tablename__ = "users"

    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(80))
    password_hash: Mapped[str] = mapped_column(String(255))
    conversations: Mapped[list["Conversation"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
```

```python
# backend/app/models/conversation.py
import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.attachment import Attachment
    from app.models.message import Message
    from app.models.user import User


class Conversation(Base):
    __tablename__ = "conversations"

    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(120), default="新对话")
    last_message_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    user: Mapped["User"] = relationship(back_populates="conversations")
    messages: Mapped[list["Message"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )
    attachments: Mapped[list["Attachment"]] = relationship(
        back_populates="conversation", cascade="all, delete-orphan"
    )
```

```python
# backend/app/models/message.py
import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any

from sqlalchemy import DateTime, ForeignKey, JSON, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.conversation import Conversation


class Message(Base):
    __tablename__ = "messages"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        index=True,
    )
    role: Mapped[str] = mapped_column(String(16))
    content: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="completed")
    model: Mapped[str | None] = mapped_column(String(80), nullable=True)
    usage: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    conversation: Mapped["Conversation"] = relationship(back_populates="messages")

    @property
    def citations(self) -> list[dict[str, Any]]:
        return (self.usage or {}).get("citations", [])
```

```python
# backend/app/models/attachment.py
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.conversation import Conversation
    from app.models.document_chunk import DocumentChunk
    from app.models.user import User


class Attachment(Base):
    __tablename__ = "attachments"

    conversation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("conversations.id", ondelete="CASCADE"),
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
    )
    original_name: Mapped[str] = mapped_column(String(255))
    content_type: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(Integer)
    object_key: Mapped[str] = mapped_column(String(512), unique=True)
    kind: Mapped[str] = mapped_column(String(16))
    status: Mapped[str] = mapped_column(String(16))
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    conversation: Mapped["Conversation"] = relationship(
        back_populates="attachments"
    )
    user: Mapped["User"] = relationship()
    chunks: Mapped[list["DocumentChunk"]] = relationship(
        back_populates="attachment", cascade="all, delete-orphan"
    )
```

```python
# backend/app/models/document_chunk.py
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Integer, Text, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base

if TYPE_CHECKING:
    from app.models.attachment import Attachment


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    __table_args__ = (
        UniqueConstraint("attachment_id", "ordinal", name="uq_chunk_ordinal"),
    )

    attachment_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("attachments.id", ondelete="CASCADE"),
        index=True,
    )
    ordinal: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    search_text: Mapped[str] = mapped_column(Text)
    char_count: Mapped[int] = mapped_column(Integer)
    attachment: Mapped["Attachment"] = relationship(back_populates="chunks")
```

All foreign keys use `ondelete="CASCADE"`. Later API/model validation enforces role and status values because MySQL enum migrations add complexity without a portability benefit.

```python
# backend/app/models/__init__.py
from app.models.attachment import Attachment
from app.models.base import Base
from app.models.conversation import Conversation
from app.models.document_chunk import DocumentChunk
from app.models.message import Message
from app.models.user import User

__all__ = [
    "Attachment",
    "Base",
    "Conversation",
    "DocumentChunk",
    "Message",
    "User",
]
```

- [ ] **Step 4: Configure Alembic and generate the initial migration**

```python
# backend/alembic/env.py
from alembic import context
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.core.config import get_settings
from app.models import Base

config = context.config
config.set_main_option("sqlalchemy.url", get_settings().database_url)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_migrations_online() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    import asyncio

    asyncio.run(run_migrations_online())
```

Run against a temporary SQLite database:

```powershell
$env:DATABASE_URL = "sqlite+aiosqlite:///./migration-check.db"
Set-Location backend
alembic revision --autogenerate -m "initial schema"
Rename-Item (Get-ChildItem alembic\versions\*initial_schema.py).FullName "0001_initial_schema.py"
alembic upgrade head
Set-Location ..
Remove-Item backend\migration-check.db
```

Inspect the generated migration and ensure all four child tables include cascading foreign keys. The committed migration must not contain autogenerate warnings.

- [ ] **Step 5: Run model tests and commit**

Run: `python -m pytest backend/tests/test_models.py -v`

Expected: PASS, 1 test.

```bash
git add backend/app/models backend/alembic backend/alembic.ini backend/tests/test_models.py
git commit -m "feat: add persistent domain model and migrations"
```

---

### Task 3: Argon2 Authentication and Redis-Allowlisted Sessions

**Files:**
- Create: `backend/app/core/security.py`
- Create: `backend/app/schemas/__init__.py`
- Create: `backend/app/schemas/auth.py`
- Create: `backend/app/services/__init__.py`
- Create: `backend/app/services/auth.py`
- Create: `backend/app/api/auth.py`
- Create: `backend/app/api/deps.py`
- Modify: `backend/app/api/router.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_auth.py`

**Interfaces:**
- Consumes: `User`, `AsyncSession`, Redis, `Settings`.
- Produces: `hash_password(password: str) -> str`, `verify_password(password: str, password_hash: str) -> bool`, `issue_session(redis, user_id, settings) -> tuple[str, str]`, `decode_session(token, settings) -> SessionClaims`, `revoke_session(redis, session_id) -> None`, dependency `current_user(request, session) -> User`, and auth routes.

`SessionClaims` is a frozen dataclass with fields `user_id: uuid.UUID`, `session_id: str`, and `expires_at: datetime`.

- [ ] **Step 1: Write failing authentication tests**

```python
# backend/tests/test_auth.py
def test_register_logout_and_login(client):
    payload = {
        "email": "Alice@Example.com",
        "display_name": "Alice",
        "password": "correct-horse-battery",
    }

    registered = client.post("/api/auth/register", json=payload)
    assert registered.status_code == 201
    assert registered.json()["email"] == "alice@example.com"
    assert "astra_session" in client.cookies

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["display_name"] == "Alice"

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401

    logged_in = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": payload["password"]},
    )
    assert logged_in.status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_login_rejects_bad_password_without_enumerating_account(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "missing@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "邮箱或密码错误"
```

- [ ] **Step 2: Run tests and verify failure**

Run: `python -m pytest backend/tests/test_auth.py -v`

Expected: FAIL with 404 for `/api/auth/register`.

- [ ] **Step 3: Implement security primitives**

```python
# backend/app/core/security.py
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import HTTPException, status
from pwdlib import PasswordHash

from app.core.config import Settings

password_hasher = PasswordHash.recommended()


@dataclass(frozen=True)
class SessionClaims:
    user_id: uuid.UUID
    session_id: str
    expires_at: datetime


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)


def session_redis_key(session_id: str) -> str:
    return f"session:{session_id}"


async def issue_session(
    redis, user_id: uuid.UUID, settings: Settings
) -> tuple[str, str]:
    session_id = secrets.token_urlsafe(24)
    expires_at = datetime.now(UTC) + timedelta(seconds=settings.session_ttl_seconds)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "jti": session_id,
            "iat": datetime.now(UTC),
            "exp": expires_at,
        },
        settings.session_secret,
        algorithm="HS256",
    )
    await redis.set(
        session_redis_key(session_id),
        str(user_id),
        ex=settings.session_ttl_seconds,
    )
    return token, session_id


def decode_session(token: str, settings: Settings) -> SessionClaims:
    try:
        payload = jwt.decode(token, settings.session_secret, algorithms=["HS256"])
        return SessionClaims(
            user_id=uuid.UUID(payload["sub"]),
            session_id=payload["jti"],
            expires_at=datetime.fromtimestamp(payload["exp"], UTC),
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="登录状态已失效",
        ) from exc


async def revoke_session(redis, session_id: str) -> None:
    await redis.delete(session_redis_key(session_id))


async def enforce_rate_limit(
    redis,
    key: str,
    *,
    limit: int,
    window_seconds: int,
) -> None:
    async with redis.pipeline(transaction=True) as pipe:
        pipe.incr(key)
        pipe.expire(key, window_seconds, nx=True)
        count, _ = await pipe.execute()
    if int(count) > limit:
        raise HTTPException(status_code=429, detail="请求过于频繁，请稍后再试")
```

Normalize email with `email.strip().lower()` before lookup and persistence.

- [ ] **Step 4: Implement auth schemas, service, dependency, routes, and cookie**

```python
# backend/app/schemas/auth.py
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class RegisterRequest(BaseModel):
    email: EmailStr
    display_name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: EmailStr) -> str:
        return str(value).strip().lower()


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    display_name: str
    created_at: datetime
```

```python
# backend/app/api/deps.py
from datetime import UTC, datetime

from fastapi import Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    decode_session,
    session_redis_key,
)
from app.models import User


async def current_user(
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> User:
    token = request.cookies.get(request.app.state.settings.session_cookie_name)
    if not token:
        raise HTTPException(status_code=401, detail="请先登录")
    claims = decode_session(token, request.app.state.settings)
    if claims.expires_at <= datetime.now(UTC):
        raise HTTPException(status_code=401, detail="登录状态已失效")
    allowed = await request.app.state.redis.get(
        session_redis_key(claims.session_id)
    )
    if allowed != str(claims.user_id):
        raise HTTPException(status_code=401, detail="登录状态已失效")
    user = await session.get(User, claims.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="用户不存在")
    request.state.session_id = claims.session_id
    return user
```

`services/auth.py` owns `register_user`, `authenticate_user`, and duplicate-email handling. `api/auth.py` must:

- Return 201 on registration and set the cookie.
- Return 200 on login and set the cookie.
- Delete the Redis key and cookie on logout with a 204 response.
- Use `response.set_cookie(key=settings.session_cookie_name, value=token, httponly=True, samesite="lax", secure=settings.cookie_secure, max_age=settings.session_ttl_seconds, path="/")`.
- Limit login/register attempts per IP with a 10-per-minute threshold.
- Use a single generic login failure message: `邮箱或密码错误`.

Add an Origin guard in `main.py` for non-GET requests: when the request has an `Origin` header, it must be present in `settings.cors_origin_list`; otherwise return 403.

- [ ] **Step 5: Run tests and commit**

Run: `python -m pytest backend/tests/test_auth.py -v`

Expected: PASS, 2 tests.

```bash
git add backend/app backend/tests/test_auth.py
git commit -m "feat: add secure user authentication"
```

---

### Task 4: Conversation CRUD, Search, and Ownership Enforcement

**Files:**
- Create: `backend/app/schemas/conversation.py`
- Create: `backend/app/services/conversations.py`
- Create: `backend/app/api/conversations.py`
- Modify: `backend/app/api/router.py`
- Test: `backend/tests/test_conversations.py`

**Interfaces:**
- Consumes: `current_user`, `AsyncSession`, all conversation models.
- Produces: `require_conversation(session, conversation_id, user_id) -> Conversation`, conversation routes, `ConversationRead`, `ConversationList`, and an opaque offset cursor.

- [ ] **Step 1: Write failing ownership and CRUD tests**

```python
# backend/tests/test_conversations.py
def test_conversation_crud_and_user_isolation(client):
    client.post(
        "/api/auth/register",
        json={
            "email": "owner@example.com",
            "display_name": "Owner",
            "password": "correct-horse-battery",
        },
    )
    created = client.post("/api/conversations", json={})
    assert created.status_code == 201
    conversation_id = created.json()["id"]
    assert created.json()["title"] == "新对话"

    client.patch(
        f"/api/conversations/{conversation_id}",
        json={"title": "周报整理"},
    )
    listed = client.get("/api/conversations?query=周报")
    assert listed.status_code == 200
    assert listed.json()["items"][0]["title"] == "周报整理"

    client.post("/api/auth/logout")
    client.post(
        "/api/auth/register",
        json={
            "email": "intruder@example.com",
            "display_name": "Intruder",
            "password": "correct-horse-battery",
        },
    )
    assert client.get(f"/api/conversations/{conversation_id}").status_code == 404
    assert client.delete(f"/api/conversations/{conversation_id}").status_code == 404
```

- [ ] **Step 2: Run tests and verify failure**

Run: `python -m pytest backend/tests/test_conversations.py -v`

Expected: FAIL with 404 for `POST /api/conversations`.

- [ ] **Step 3: Implement schemas and ownership helper**

```python
# backend/app/schemas/conversation.py
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ConversationCreate(BaseModel):
    title: str = Field(default="新对话", min_length=1, max_length=120)


class ConversationUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=120)


class ConversationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    last_message_at: datetime | None
    created_at: datetime
    updated_at: datetime


class ConversationList(BaseModel):
    items: list[ConversationRead]
    next_cursor: str | None
```

```python
# backend/app/services/conversations.py
import base64
import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Conversation


async def require_conversation(
    session: AsyncSession,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Conversation:
    conversation = await session.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="会话不存在")
    return conversation


def encode_cursor(offset: int) -> str:
    return base64.urlsafe_b64encode(str(offset).encode()).decode()


def decode_cursor(cursor: str | None) -> int:
    if not cursor:
        return 0
    try:
        return max(0, int(base64.urlsafe_b64decode(cursor).decode()))
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(status_code=400, detail="分页游标无效") from None
```

- [ ] **Step 4: Implement endpoints**

Create `/api/conversations` routes with these exact contracts:

- `GET /api/conversations`: `query` optional, `cursor` optional, `limit` from 1 to 100 with default 30; order by `coalesce(last_message_at, created_at) DESC, created_at DESC`; return `{items, next_cursor}`. Use SQLAlchemy `func.coalesce`, not MySQL-unsupported `NULLS LAST`.
- `POST /api/conversations`: 201, current user's ID assigned server-side.
- `GET /api/conversations/{id}`: returns `ConversationRead`.
- `PATCH /api/conversations/{id}`: updates title and returns `ConversationRead`.
- `DELETE /api/conversations/{id}`: 204.

Use `.offset(offset).limit(limit + 1)` and issue `next_cursor` only when an extra row exists. Always call `require_conversation` before read, update, or delete by ID.

- [ ] **Step 5: Run tests and commit**

Run: `python -m pytest backend/tests/test_conversations.py -v`

Expected: PASS, 1 test.

```bash
git add backend/app backend/tests/test_conversations.py
git commit -m "feat: add conversation history and ownership checks"
```

---

### Task 5: DeepSeek-Compatible Streaming Client and Chat SSE

**Files:**
- Create: `backend/app/schemas/message.py`
- Create: `backend/app/services/model.py`
- Create: `backend/app/services/chat.py`
- Create: `backend/app/api/messages.py`
- Modify: `backend/app/api/router.py`
- Modify: `backend/app/main.py`
- Modify: `backend/tests/conftest.py`
- Test: `backend/tests/test_model_client.py`
- Test: `backend/tests/test_chat_stream.py`

**Interfaces:**
- Consumes: owned conversations, prior messages, Redis, and model configuration.
- Produces: `ModelStreamChunk`, `ChatModel`, `DeepSeekClient`, `MockChatModel`, `build_model_client(settings)`, `encode_sse(event, payload)`, chat streaming/regeneration/cancellation routes, and `MessageRead`.

```python
@dataclass
class ModelStreamChunk:
    content: str = ""
    usage: dict[str, int] | None = None


class ChatModel(Protocol):
    def stream(
        self,
        messages: list[dict[str, str]],
        model: str,
        *,
        temperature: float = 0.7,
    ) -> AsyncIterator[ModelStreamChunk]:
        pass
```

- [ ] **Step 1: Write failing model and SSE tests**

```python
# backend/tests/test_model_client.py
import httpx
import pytest

from app.core.config import Settings
from app.services.model import DeepSeekClient


@pytest.mark.asyncio
async def test_deepseek_client_parses_content_and_usage():
    stream_body = (
        'data: {"choices":[{"delta":{"content":"你"}}]}\n\n'
        'data: {"choices":[{"delta":{"content":"好"}}]}\n\n'
        'data: {"choices":[{"delta":{},"finish_reason":"stop"}],'
        '"usage":{"prompt_tokens":3,"completion_tokens":2}}\n\n'
        "data: [DONE]\n\n"
    )

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"] == "Bearer test-key"
        return httpx.Response(200, text=stream_body)

    client = DeepSeekClient(
        Settings(
            deepseek_api_key="test-key",
            session_secret="test-session-secret-at-least-32-bytes",
        ),
        transport=httpx.MockTransport(handler),
    )
    chunks = [
        chunk
        async for chunk in client.stream(
            [{"role": "user", "content": "hi"}],
            "deepseek-chat",
        )
    ]

    assert "".join(chunk.content for chunk in chunks) == "你好"
    assert chunks[-1].usage == {"prompt_tokens": 3, "completion_tokens": 2}
```

```python
# backend/tests/test_chat_stream.py
def test_stream_persists_messages_and_emits_sse(client):
    client.post(
        "/api/auth/register",
        json={
            "email": "stream@example.com",
            "display_name": "Stream",
            "password": "correct-horse-battery",
        },
    )
    conversation_id = client.post("/api/conversations", json={}).json()["id"]

    response = client.post(
        f"/api/conversations/{conversation_id}/messages/stream",
        json={"content": "介绍一下你自己"},
    )

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert "event: meta" in response.text
    assert "event: delta" in response.text
    assert "event: done" in response.text
    messages = client.get(
        f"/api/conversations/{conversation_id}/messages"
    ).json()["items"]
    assert [item["role"] for item in messages] == ["user", "assistant"]
    assert messages[-1]["content"] == "这是本地演示回复。"
```

- [ ] **Step 2: Run tests and verify failure**

Run: `python -m pytest backend/tests/test_model_client.py backend/tests/test_chat_stream.py -v`

Expected: FAIL because `DeepSeekClient` and message routes do not exist.

- [ ] **Step 3: Implement deterministic mock and DeepSeek HTTP client**

`MockChatModel` streams `这是本地演示回复。` in three chunks and yields final usage `{"prompt_tokens": 8, "completion_tokens": 8}`.

`DeepSeekClient` requirements:

- Build URL as `settings.deepseek_base_url.rstrip("/") + "/chat/completions"`.
- Send `model`, `messages`, `temperature`, `stream: true`, and `stream_options: {"include_usage": true}`.
- Parse only `data:` lines, skip `[DONE]`, and tolerate malformed/empty JSON lines.
- Yield `ModelStreamChunk(content="text")`; usage may appear before `[DONE]`.
- Retry one time with 0.5 seconds backoff only when no content has been yielded and the response is 429 or 5xx.
- Raise `ModelNotConfigured` when the key is empty and `ModelRequestError` for unusable responses.
- Never log headers or request bodies containing the key.

```python
# backend/app/services/model.py (core factory and event shape)
from dataclasses import dataclass
from typing import AsyncIterator, Protocol


@dataclass
class ModelStreamChunk:
    content: str = ""
    usage: dict[str, int] | None = None


class ChatModel(Protocol):
    def stream(
        self,
        messages: list[dict[str, str]],
        model: str,
        *,
        temperature: float = 0.7,
    ) -> AsyncIterator[ModelStreamChunk]:
        pass


def build_model_client(settings) -> ChatModel:
    if settings.deepseek_mock:
        return MockChatModel()
    return DeepSeekClient(settings)
```

- [ ] **Step 4: Implement message schemas, SSE encoding, persistence, and routes**

```python
# backend/app/schemas/message.py
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=8000)


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    role: Literal["user", "assistant"]
    content: str
    status: Literal["pending", "completed", "stopped", "failed"]
    model: str | None
    error_code: str | None
    created_at: datetime


class MessageList(BaseModel):
    items: list[MessageRead]
```

```python
# backend/app/services/chat.py
import json


def encode_sse(event: str, payload: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"
```

The streaming route must perform this sequence:

1. Validate ownership and content.
2. Create and commit the user message with status `completed`.
3. Replace title `新对话` with the first 30 non-whitespace characters.
4. Load up to 20 previous completed/stopped messages and prepend a system instruction.
5. Create a pending assistant message and commit.
6. Return `StreamingResponse` with a fresh DB session in the generator.
7. Emit `meta` with `stream_id`, user/assistant message IDs, model, and empty citations.
8. Accumulate model text, yield `delta` events, and check Redis key `chat:cancel:{stream_id}` between chunks.
9. On normal completion persist content, update `last_message_at`, emit `done`, and delete the cancellation key.
10. On cancellation persist partial content as `stopped`; on failure persist `failed`, emit `error` with `{code, message, retryable}`, and never expose an exception traceback.
11. Set headers `Cache-Control: no-cache` and `X-Accel-Buffering: no`.

Keep model context under a 28,000-character budget. Always retain the system
instruction, current user turn, and highest-ranked document block; add recent
history newest-first until the budget is reached. Task 8 replaces the base
system string with the grounded instruction without changing this trimming
rule.

Add:

- `GET /api/conversations/{id}/messages`
- `POST /api/conversations/{id}/messages/stream`
- `POST /api/conversations/{id}/messages/{message_id}/regenerate/stream`
- `POST /api/conversations/{id}/streams/{stream_id}/cancel`

Regeneration repeats the latest user turn to create a new assistant message without deleting prior history. Cancellation sets `chat:cancel:{stream_id}` to `1` with a 60-second TTL.

Update the app factory signature to add
`redis_client: Any | None = None` and `model_client: ChatModel | None = None`
as keyword-only parameters. Resolve the model before constructing the app:

```python
app_model = model_client if model_client is not None else build_model_client(app_settings)
```

Store `app_model` on `app.state.model` inside the existing lifespan and keep it available while streaming. Update the test fixture:

```python
@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    fake_redis = FakeRedis(decode_responses=True)
    model = MockChatModel()
    app = create_app(
        test_settings,
        redis_client=fake_redis,
        model_client=model,
    )
    with TestClient(app) as test_client:
        yield test_client
```

- [ ] **Step 5: Run streaming tests and commit**

Run: `python -m pytest backend/tests/test_model_client.py backend/tests/test_chat_stream.py -v`

Expected: PASS, 2 tests.

```bash
git add backend
git commit -m "feat: add DeepSeek-compatible streaming chat"
```

---

### Task 6: Private MinIO Attachments and Queue Dispatch

**Files:**
- Create: `backend/app/services/storage.py`
- Create: `backend/app/core/minio_storage.py`
- Create: `backend/app/services/task_queue.py`
- Create: `backend/app/schemas/attachment.py`
- Create: `backend/app/api/attachments.py`
- Create: `backend/tests/fakes.py`
- Modify: `backend/app/api/router.py`
- Modify: `backend/app/main.py`
- Modify: `backend/tests/conftest.py`
- Test: `backend/tests/test_attachments.py`

**Interfaces:**
- Consumes: owned conversations, Redis, MinIO settings.
- Produces: `ObjectStorage` protocol, `DocumentQueue` protocol, `MinioStorage`, `ArqDocumentQueue`, `validate_upload(filename, content_type, size, max_mb)`, attachment routes, and `AttachmentRead`.

```python
class ObjectStorage(Protocol):
    async def ensure_bucket(self) -> None:
        pass

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        pass

    async def get(self, key: str) -> bytes:
        pass

    async def delete(self, key: str) -> None:
        pass


class DocumentQueue(Protocol):
    async def enqueue(self, attachment_id: uuid.UUID) -> None:
        pass
```

- [ ] **Step 1: Write failing upload, queue, and ownership tests**

```python
# backend/tests/fakes.py
import uuid


class FakeObjectStorage:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.content_types: dict[str, str] = {}

    async def ensure_bucket(self) -> None:
        return None

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        self.objects[key] = data
        self.content_types[key] = content_type

    async def get(self, key: str) -> bytes:
        return self.objects[key]

    async def delete(self, key: str) -> None:
        self.objects.pop(key, None)


class FakeDocumentQueue:
    def __init__(self) -> None:
        self.jobs: list[uuid.UUID] = []

    async def enqueue(self, attachment_id: uuid.UUID) -> None:
        self.jobs.append(attachment_id)
```

```python
# backend/tests/test_attachments.py
import io


def test_txt_upload_is_private_and_enqueued(client):
    client.post(
        "/api/auth/register",
        json={
            "email": "files@example.com",
            "display_name": "Files",
            "password": "correct-horse-battery",
        },
    )
    conversation_id = client.post("/api/conversations", json={}).json()["id"]

    uploaded = client.post(
        f"/api/conversations/{conversation_id}/attachments",
        files={"file": ("notes.txt", b"hello document", "text/plain")},
    )

    assert uploaded.status_code == 201
    body = uploaded.json()
    assert body["status"] == "processing"
    assert body["kind"] == "document"
    assert client.app.state.document_queue.jobs[0].__str__() == body["id"]
    assert body["object_key"] not in str(client.get("/api/conversations").json())

    content = client.get(f"/api/attachments/{body['id']}/content")
    assert content.status_code == 200
    assert content.content == b"hello document"


def test_upload_rejects_unsupported_extension(client):
    client.post(
        "/api/auth/register",
        json={
            "email": "reject@example.com",
            "display_name": "Reject",
            "password": "correct-horse-battery",
        },
    )
    conversation_id = client.post("/api/conversations", json={}).json()["id"]
    response = client.post(
        f"/api/conversations/{conversation_id}/attachments",
        files={"file": ("script.exe", b"MZ", "application/octet-stream")},
    )
    assert response.status_code == 415
```

- [ ] **Step 2: Run tests and verify failure**

Run: `python -m pytest backend/tests/test_attachments.py -v`

Expected: FAIL with 404 for the attachment upload route.

- [ ] **Step 3: Implement validation and storage adapters**

Use these document and image extension sets:

```python
DOCUMENT_TYPES = {
    ".pdf": {"application/pdf"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",
    },
    ".txt": {"text/plain", "application/octet-stream"},
    ".md": {"text/markdown", "text/plain", "application/octet-stream"},
}
IMAGE_TYPES = {
    ".png": {"image/png"},
    ".jpg": {"image/jpeg"},
    ".jpeg": {"image/jpeg"},
    ".webp": {"image/webp"},
    ".gif": {"image/gif"},
}
```

`validate_upload` returns `("document" | "image", safe_suffix)`. Reject empty names, uncompressed size `0`, size over `max_mb * 1024 * 1024` with 413, and unsupported extension/MIME pairs with 415.

`MinioStorage` wraps `Minio` with:

- `ensure_bucket`: `bucket_exists`, then `make_bucket` if absent.
- `put`: `await asyncio.to_thread(self.client.put_object, self.bucket, key, io.BytesIO(data), len(data), content_type=content_type)`.
- `get`: `await asyncio.to_thread(self.client.get_object, self.bucket, key)` and close/release the response in a `finally` block.
- `delete`: ignore missing object only.
- Server-generated key: `conversations/{conversation_id}/{uuid4()}{suffix}`.

- [ ] **Step 4: Implement attachment APIs and app wiring**

```python
# backend/app/schemas/attachment.py
import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class AttachmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    conversation_id: uuid.UUID
    original_name: str
    content_type: str
    size_bytes: int
    kind: Literal["document", "image"]
    status: Literal["uploaded", "processing", "ready", "failed"]
    error_message: str | None
    created_at: datetime
    updated_at: datetime
```

Implement:

- `POST /api/conversations/{id}/attachments`: ownership check, read at most `max_bytes + 1` bytes, validate, store private object, create DB row, set documents to `processing`, enqueue, return 201. If enqueue fails, set the attachment to `failed` with a safe queue error and return 503.
- `GET /api/conversations/{id}/attachments`: owner-only list ordered newest first.
- `GET /api/attachments/{id}/content`: resolve attachment through its conversation's `user_id`, return `Response` with original bytes and safe `Content-Disposition`.
- `DELETE /api/attachments/{id}`: delete DB row, then storage object; 204.

Images are marked `ready` immediately and are never enqueued.

Modify `create_app` to accept `storage=None` and `document_queue=None`. In tests pass `FakeObjectStorage` and `FakeDocumentQueue`; in production create `MinioStorage`, call `ensure_bucket`, create an ARQ pool, and wrap it in `ArqDocumentQueue`. Close the ARQ pool during lifespan shutdown.

Update conversation deletion here so it removes every attachment object from
storage before deleting the conversation row, deletes
`rag:version:{conversation_id}`, and remains idempotent when an object is
already absent. MySQL cascades then remove attachment/chunk/message rows.

- [ ] **Step 5: Run attachment tests and commit**

Run: `python -m pytest backend/tests/test_attachments.py -v`

Expected: PASS, 2 tests.

```bash
git add backend
git commit -m "feat: add private MinIO attachments and queueing"
```

---

### Task 7: ARQ Worker for Text Extraction and Chunk Indexing

**Files:**
- Create: `backend/app/services/documents.py`
- Create: `backend/app/worker/__init__.py`
- Create: `backend/app/worker/tasks.py`
- Modify: `backend/app/main.py`
- Modify: `backend/tests/conftest.py`
- Test: `backend/tests/test_documents.py`

**Interfaces:**
- Consumes: `ObjectStorage`, attachment/chunk models, async session factory, optional Redis.
- Produces: `extract_text(data, suffix) -> str`, `chunk_text(text, size=800, overlap=120) -> list[str]`, `searchable_text(text) -> str`, `ingest_attachment(attachment_id, sessionmaker, storage, redis=None) -> str`, and ARQ `WorkerSettings`.

- [ ] **Step 1: Write failing extraction and ingestion tests**

```python
# backend/tests/test_documents.py
import io

import pytest
from docx import Document
from reportlab.pdfgen import canvas
from sqlalchemy import select

from app.models import Attachment, Conversation, DocumentChunk, User
from app.services.documents import chunk_text, extract_text, ingest_attachment


def test_chunk_text_uses_overlap():
    chunks = chunk_text("a" * 900, size=800, overlap=120)
    assert [len(chunk) for chunk in chunks] == [800, 220]
    assert chunks[0][-120:] == chunks[1][:120]


@pytest.mark.asyncio
async def test_worker_indexes_docx(
    isolated_sessionmaker,
    fake_storage,
):
    docx_buffer = io.BytesIO()
    document = Document()
    document.add_paragraph("项目代号是北极星。")
    document.save(docx_buffer)
    data = docx_buffer.getvalue()

    async with isolated_sessionmaker() as session:
        user = User(
            email="worker@example.com",
            display_name="Worker",
            password_hash="hash",
        )
        conversation = Conversation(user=user)
        attachment = Attachment(
            conversation=conversation,
            user=user,
            original_name="brief.docx",
            content_type=(
                "application/vnd.openxmlformats-officedocument."
                "wordprocessingml.document"
            ),
            size_bytes=len(data),
            object_key="conversations/test/brief.docx",
            kind="document",
            status="processing",
        )
        session.add(attachment)
        await session.commit()
        attachment_id = attachment.id
        await fake_storage.put(attachment.object_key, data, attachment.content_type)

    status = await ingest_attachment(
        attachment_id,
        isolated_sessionmaker,
        fake_storage,
    )
    assert status == "ready"

    async with isolated_sessionmaker() as session:
        attachment = await session.get(Attachment, attachment_id)
        chunks = list(
            (
                await session.scalars(
                    select(DocumentChunk).where(
                        DocumentChunk.attachment_id == attachment_id
                    )
                )
            ).all()
        )
        assert attachment.status == "ready"
        assert len(chunks) == 1
        assert "北极星" in chunks[0].content
```

- [ ] **Step 2: Run tests and verify failure**

Run: `python -m pytest backend/tests/test_documents.py -v`

Expected: FAIL because `app.services.documents` does not exist.

- [ ] **Step 3: Implement extraction, chunking, and ingestion**

```python
# backend/app/services/documents.py
import io
import uuid
from pathlib import PurePath

import jieba
from docx import Document
from pypdf import PdfReader
from sqlalchemy import delete

from app.models import Attachment, DocumentChunk


def extract_text(data: bytes, suffix: str) -> str:
    suffix = suffix.lower()
    if suffix == ".pdf":
        reader = PdfReader(io.BytesIO(data))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    if suffix == ".docx":
        document = Document(io.BytesIO(data))
        return "\n".join(
            paragraph.text for paragraph in document.paragraphs if paragraph.text.strip()
        )
    if suffix in {".txt", ".md"}:
        return data.decode("utf-8-sig", errors="replace")
    raise ValueError("Unsupported document type")


def chunk_text(text: str, size: int = 800, overlap: int = 120) -> list[str]:
    normalized = " ".join(text.split())
    if not normalized:
        return []
    chunks: list[str] = []
    step = size - overlap
    for start in range(0, len(normalized), step):
        chunk = normalized[start : start + size]
        if chunk:
            chunks.append(chunk)
        if start + size >= len(normalized):
            break
    return chunks


def searchable_text(text: str) -> str:
    return " ".join(
        token.strip()
        for token in jieba.cut_for_search(text.lower())
        if token.strip()
    )


async def ingest_attachment(
    attachment_id: uuid.UUID,
    sessionmaker,
    storage,
    redis=None,
) -> str:
    async with sessionmaker() as session:
        attachment = await session.get(Attachment, attachment_id)
        if attachment is None:
            raise ValueError("Attachment no longer exists")
        suffix = PurePath(attachment.original_name).suffix.lower()
        try:
            data = await storage.get(attachment.object_key)
            text = extract_text(data, suffix)
            chunks = chunk_text(text)
            if not chunks:
                raise ValueError("文档中没有可解析的文本")
            await session.execute(
                delete(DocumentChunk).where(
                    DocumentChunk.attachment_id == attachment_id
                )
            )
            session.add_all(
                [
                    DocumentChunk(
                        attachment_id=attachment_id,
                        ordinal=index,
                        content=chunk,
                        search_text=searchable_text(chunk),
                        char_count=len(chunk),
                    )
                    for index, chunk in enumerate(chunks)
                ]
            )
            attachment.status = "ready"
            attachment.error_message = None
            await session.commit()
        except Exception as exc:
            await session.rollback()
            attachment = await session.get(Attachment, attachment_id)
            if attachment is not None:
                attachment.status = "failed"
                attachment.error_message = str(exc)[:300]
                await session.commit()
            raise

        if redis is not None:
            try:
                await redis.incr(f"rag:version:{attachment.conversation_id}")
            except Exception:
                pass
        return attachment.status
```

Implementation requirements:

- PDF: `PdfReader(io.BytesIO(data))`, join page text with `\n\n`.
- DOCX: `Document(io.BytesIO(data))`, join paragraph text that is not blank.
- Generate `searchable_text` with `jieba.cut_for_search`; keep non-whitespace tokens and join with spaces.
- Delete existing chunks before rebuilding.
- Use a single transaction to replace chunks and set attachment `ready`.
- On extraction/storage/database failure, set `failed` and a safe error summary of at most 300 characters, then re-raise for ARQ logging.
- If Redis is provided, increment `rag:version:{conversation_id}` after success.

```python
# backend/app/worker/tasks.py
import uuid

from arq.connections import RedisSettings
from redis.asyncio import from_url

from app.core.config import get_settings
from app.core.database import create_engine_and_sessionmaker
from app.core.minio_storage import MinioStorage
from app.services.documents import ingest_attachment


async def startup(ctx):
    settings = get_settings()
    engine, sessionmaker = create_engine_and_sessionmaker(settings.database_url)
    storage = MinioStorage(settings)
    await storage.ensure_bucket()
    redis = from_url(settings.redis_url, decode_responses=True)
    ctx.update(
        settings=settings,
        engine=engine,
        sessionmaker=sessionmaker,
        storage=storage,
        redis=redis,
    )


async def shutdown(ctx):
    await ctx["redis"].aclose()
    await ctx["engine"].dispose()


async def process_attachment(ctx, attachment_id: str):
    return await ingest_attachment(
        uuid.UUID(attachment_id),
        ctx["sessionmaker"],
        ctx["storage"],
        ctx["redis"],
    )


class WorkerSettings:
    functions = [process_attachment]
    on_startup = startup
    on_shutdown = shutdown
    redis_settings = RedisSettings.from_dsn(get_settings().redis_url)
    max_jobs = 2
    job_timeout = 300
    keep_result = 3600
```

Modify upload dispatch so ARQ job name is exactly `process_attachment` and the argument is the UUID string.

- [ ] **Step 4: Add isolated worker fixtures and run tests**

```python
# backend/tests/conftest.py additions
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.models import Base
from tests.fakes import FakeObjectStorage


@pytest.fixture
async def isolated_sessionmaker(test_settings):
    engine = create_async_engine(test_settings.database_url)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    yield async_sessionmaker(engine, expire_on_commit=False)
    await engine.dispose()


@pytest.fixture
def fake_storage() -> FakeObjectStorage:
    return FakeObjectStorage()
```

Run: `python -m pytest backend/tests/test_documents.py -v`

Expected: PASS, 2 tests.

- [ ] **Step 5: Commit**

```bash
git add backend
git commit -m "feat: add asynchronous document extraction worker"
```

---

### Task 8: BM25 Retrieval, Citations, and Chat Context Integration

**Files:**
- Create: `backend/app/services/retrieval.py`
- Modify: `backend/app/schemas/message.py`
- Modify: `backend/app/models/message.py`
- Modify: `backend/app/services/chat.py`
- Modify: `backend/app/api/messages.py`
- Modify: `backend/app/api/attachments.py`
- Modify: `backend/app/worker/tasks.py`
- Modify: `backend/tests/conftest.py`
- Test: `backend/tests/test_retrieval.py`

**Interfaces:**
- Consumes: indexed `DocumentChunk` rows, attachments, Redis, current conversation.
- Produces: `Citation`, `RetrievalResult`, `retrieve_chunks(session, redis, conversation_id, query) -> RetrievalResult`, `build_grounded_system_prompt(citations) -> str`, and citation data in `meta` plus historical message responses.

```python
@dataclass
class Citation:
    index: int
    attachment_id: uuid.UUID
    attachment_name: str
    ordinal: int
    excerpt: str
    score: float


@dataclass
class RetrievalResult:
    citations: list[Citation]
    prompt_block: str
    cache_hit: bool = False
```

- [ ] **Step 1: Write failing ranking and integration tests**

```python
# backend/tests/test_retrieval.py
from uuid import UUID

import pytest
from httpx import AsyncClient

from app.models import Attachment, DocumentChunk
from app.services.retrieval import bm25_rank


def test_bm25_prefers_exact_document_term():
    documents = [
        "北极星项目的负责人是林然。",
        "这是一段与天气有关的普通文本。",
    ]
    ranked = bm25_rank("北极星项目负责人", documents, top_k=1)
    assert ranked[0][0] == 0
    assert ranked[0][1] > 0


@pytest.mark.asyncio
async def test_chat_meta_contains_document_citation(rag_app, rag_client: AsyncClient):
    await rag_client.post(
        "/api/auth/register",
        json={
            "email": "rag@example.com",
            "display_name": "RAG",
            "password": "correct-horse-battery",
        },
    )
    conversation_id = (
        await rag_client.post("/api/conversations", json={})
    ).json()["id"]
    uploaded = (
        await rag_client.post(
            f"/api/conversations/{conversation_id}/attachments",
            files={
                "file": (
                    "project.md",
                    "项目代号是北极星，负责人是林然。".encode(),
                    "text/markdown",
                )
            },
        )
    ).json()

    async with rag_app.state.sessionmaker() as session:
        attachment = await session.get(Attachment, UUID(uploaded["id"]))
        attachment.status = "ready"
        session.add(
            DocumentChunk(
                attachment_id=attachment.id,
                ordinal=0,
                content="项目代号是北极星，负责人是林然。",
                search_text="北极星 项目 负责人 林然",
                char_count=17,
            )
        )
        await session.commit()

    response = await rag_client.post(
        f"/api/conversations/{conversation_id}/messages/stream",
        json={"content": "北极星项目的负责人是谁？"},
    )

    assert response.status_code == 200
    assert '"attachment_name": "project.md"' in response.text
    assert "[1]" in rag_app.state.model.calls[-1][-1]["content"]
```

The test marks the uploaded file ready directly in SQLAlchemy, which is deterministic and exercises retrieval plus the real SSE route without depending on worker timing.

- [ ] **Step 2: Run tests and verify failure**

Run: `python -m pytest backend/tests/test_retrieval.py -v`

Expected: FAIL because `app.services.retrieval` does not exist.

- [ ] **Step 3: Implement BM25 and Redis cache**

Use `jieba.lcut_for_search` for tokenization. `bm25_rank(query, documents, top_k=6, k1=1.5, b=0.75)` returns `list[tuple[int, float]]`, excludes zero scores, sorts by descending score then ascending index, and is unit-testable without a database.

Database retrieval requirements:

- Join `DocumentChunk` to `Attachment` and filter `Attachment.conversation_id`.
- Include attachment status `ready`.
- Cap source text at 2,000 chunks for the first version.
- Build citations whose excerpts are at most 280 characters.
- Cache serialized results for 120 seconds at `rag:{conversation_id}:{version}:{sha256(query)}`.
- Read version from `rag:version:{conversation_id}`, treating a missing key as `0`.
- Cache keys must include all citation fields required to reconstruct `Citation`.
- When no positive-scoring chunk exists, return empty citations and an empty prompt block.

- [ ] **Step 4: Integrate citations into streaming and history**

Add async app/client fixtures so the test and HTTP call share one event loop:

```python
@pytest.fixture
def rag_app(test_settings):
    from fakeredis.aioredis import FakeRedis
    from app.main import create_app
    from app.services.model import MockChatModel
    from tests.fakes import FakeDocumentQueue, FakeObjectStorage

    app = create_app(
        test_settings,
        redis_client=FakeRedis(decode_responses=True),
        model_client=MockChatModel(),
        storage=FakeObjectStorage(),
        document_queue=FakeDocumentQueue(),
    )
    return app


@pytest.fixture
async def rag_client(rag_app):
    from httpx import ASGITransport

    async with rag_app.router.lifespan_context(rag_app):
        async with AsyncClient(
            transport=ASGITransport(app=rag_app),
            base_url="http://test",
        ) as client:
            yield client
```

Add a read-only `Message.citations` property returning `(usage or {}).get("citations", [])`. Extend `MessageRead` with `citations: list[Citation] = []`.

`build_grounded_system_prompt` must return text equivalent to:

```text
你是一个严谨的对话助手。优先依据下方文档片段回答；无法从片段确定时明确说明。
引用文档信息时使用 [1]、[2] 编号，不要编造来源。

[1] 来源：project.md，片段 0
项目代号是北极星，负责人是林然。

[2] 来源：notes.md，片段 3
发布日期是 2026 年 11 月。
```

At stream start:

1. Retrieve citations for the current user query.
2. Put the grounded prompt before recent history.
3. Include citations in the `meta` event.
4. On final persistence, store model usage plus `"citations": [citation_to_dict(citation) for citation in citations]` in `Message.usage`.

`citation_to_dict` is a shared helper that returns `asdict(citation)` after converting `attachment_id` to `str`, so SQLAlchemy JSON serialization remains valid. Retrieval cache decoding converts that string back to `UUID`.

Invalidate or version RAG cache after successful ingestion and after attachment deletion by incrementing `rag:version:{conversation_id}`. Deleting a conversation must also delete its version key.

- [ ] **Step 5: Run tests and commit**

Run: `python -m pytest backend/tests/test_retrieval.py backend/tests/test_chat_stream.py -v`

Expected: PASS, 3 tests.

```bash
git add backend
git commit -m "feat: add document-grounded retrieval and citations"
```

---

### Task 9: Backend Containers and Docker Middleware Stack

**Files:**
- Create: `.env.example`
- Create: `backend/Dockerfile`
- Create: `backend/.dockerignore`
- Create: `compose.yml`
- Modify: `backend/pyproject.toml`
- Modify: `backend/app/api/health.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/test_health.py`

- [ ] **Step 1: Add a failing readiness test**

```python
def test_ready_health_checks_dependencies(client):
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": True, "redis": True, "storage": True},
    }
```

- [ ] **Step 2: Run the test and verify failure**

Run: `python -m pytest backend/tests/test_health.py::test_ready_health_checks_dependencies -v`

Expected: FAIL with 404.

- [ ] **Step 3: Implement readiness checks and container image**

Readiness performs `SELECT 1` through `app.state.sessionmaker`, `await redis.ping()`, and `await storage.ensure_bucket()`. Catch failures and return HTTP 503 with each check's boolean value.

Add `cryptography>=44,<47` to backend dependencies for MySQL 8 authentication.

```dockerfile
# backend/Dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml ./
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini ./
RUN pip install .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```text
# backend/.dockerignore
__pycache__/
.pytest_cache/
tests/
*.db
.venv/
```

- [ ] **Step 4: Create environment template and Compose stack**

```dotenv
# .env.example
DEEPSEEK_API_KEY=sk-your-deepseek-api-key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
DEEPSEEK_MOCK=false

MYSQL_DATABASE=agent
MYSQL_USER=agent
MYSQL_PASSWORD=agent_password
MYSQL_ROOT_PASSWORD=root_password
MYSQL_PORT=3306

REDIS_PORT=6379
MINIO_ROOT_USER=agent
MINIO_ROOT_PASSWORD=agent_password
MINIO_API_PORT=9000
MINIO_CONSOLE_PORT=9001

BACKEND_PORT=8000
FRONTEND_PORT=8080
SESSION_SECRET=replace-with-a-random-secret-at-least-32-chars
COOKIE_SECURE=false
CORS_ORIGINS=http://localhost:5173,http://localhost:8080
MAX_UPLOAD_MB=20
```

```yaml
# compose.yml
name: astra-chat

services:
  mysql:
    image: mysql:8.4
    restart: unless-stopped
    command:
      - --character-set-server=utf8mb4
      - --collation-server=utf8mb4_unicode_ci
    environment:
      MYSQL_DATABASE: ${MYSQL_DATABASE}
      MYSQL_USER: ${MYSQL_USER}
      MYSQL_PASSWORD: ${MYSQL_PASSWORD}
      MYSQL_ROOT_PASSWORD: ${MYSQL_ROOT_PASSWORD}
    ports:
      - "${MYSQL_PORT:-3306}:3306"
    volumes:
      - mysql_data:/var/lib/mysql
    healthcheck:
      test:
        - CMD-SHELL
        - mysqladmin ping -h localhost -u root -p"$${MYSQL_ROOT_PASSWORD}" --silent
      interval: 5s
      timeout: 5s
      retries: 20

  redis:
    image: redis:7.4-alpine
    restart: unless-stopped
    command: redis-server --appendonly yes
    ports:
      - "${REDIS_PORT:-6379}:6379"
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 20

  minio:
    image: minio/minio:RELEASE.2025-04-22T22-12-26Z
    restart: unless-stopped
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: ${MINIO_ROOT_USER}
      MINIO_ROOT_PASSWORD: ${MINIO_ROOT_PASSWORD}
    ports:
      - "${MINIO_API_PORT:-9000}:9000"
      - "${MINIO_CONSOLE_PORT:-9001}:9001"
    volumes:
      - minio_data:/data
    healthcheck:
      test:
        - CMD
        - curl
        - -f
        - http://localhost:9000/minio/health/live
      interval: 5s
      timeout: 5s
      retries: 20

  backend:
    build:
      context: ./backend
    restart: unless-stopped
    env_file:
      - .env
    environment:
      DATABASE_URL: mysql+aiomysql://${MYSQL_USER}:${MYSQL_PASSWORD}@mysql:3306/${MYSQL_DATABASE}
      REDIS_URL: redis://redis:6379/0
      MINIO_ENDPOINT: minio:9000
      MINIO_ACCESS_KEY: ${MINIO_ROOT_USER}
      MINIO_SECRET_KEY: ${MINIO_ROOT_PASSWORD}
      MINIO_BUCKET: agent-files
      DEEPSEEK_MOCK: ${DEEPSEEK_MOCK:-false}
    command:
      - sh
      - -c
      - alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000
    ports:
      - "${BACKEND_PORT:-8000}:8000"
    depends_on:
      mysql:
        condition: service_healthy
      redis:
        condition: service_healthy
      minio:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - curl
        - -f
        - http://localhost:8000/health/ready
      interval: 5s
      timeout: 5s
      retries: 30

  worker:
    build:
      context: ./backend
    restart: unless-stopped
    env_file:
      - .env
    environment:
      DATABASE_URL: mysql+aiomysql://${MYSQL_USER}:${MYSQL_PASSWORD}@mysql:3306/${MYSQL_DATABASE}
      REDIS_URL: redis://redis:6379/0
      MINIO_ENDPOINT: minio:9000
      MINIO_ACCESS_KEY: ${MINIO_ROOT_USER}
      MINIO_SECRET_KEY: ${MINIO_ROOT_PASSWORD}
      MINIO_BUCKET: agent-files
    command: ["arq", "app.worker.tasks.WorkerSettings"]
    depends_on:
      backend:
        condition: service_healthy

volumes:
  mysql_data:
  redis_data:
  minio_data:
```

- [ ] **Step 5: Validate and start middleware**

```powershell
Copy-Item .env.example .env
$docker = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin\docker.exe"
& $docker compose config --quiet
& $docker compose up -d mysql redis minio
& $docker compose ps
```

Expected: all three middleware containers report `healthy`. Keep `.env` ignored by Git. If Docker Desktop's CLI is not on PATH, the explicit path above is the local fallback.

Run backend tests and commit:

```powershell
python -m pytest backend/tests -v
git add .env.example backend/Dockerfile backend/.dockerignore backend/pyproject.toml backend/app compose.yml
git commit -m "feat: add Dockerized application middleware"
```

---

### Task 10: Vue Foundation, Authentication Screen, and Session Bootstrap

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/index.html`
- Create: `frontend/tsconfig.json`
- Create: `frontend/tsconfig.app.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/src/env.d.ts`
- Create: `frontend/src/main.ts`
- Create: `frontend/src/App.vue`
- Create: `frontend/src/router/index.ts`
- Create: `frontend/src/services/api.ts`
- Create: `frontend/src/types/api.ts`
- Create: `frontend/src/stores/auth.ts`
- Create: `frontend/src/views/AuthView.vue`
- Create: `frontend/src/views/ChatView.vue`
- Create: `frontend/src/styles/main.css`
- Create: `frontend/tests/api.spec.ts`

**Interfaces:**
- Consumes: `/api/auth/*` endpoints.
- Produces: typed `User`, `Conversation`, `Message`, `Attachment`; `ApiError`; `apiRequest<T>`; `useAuthStore`; routes `/login` and `/`; a complete authentication screen.

- [ ] **Step 1: Write a failing API error test**

```typescript
// frontend/tests/api.spec.ts
import { describe, expect, it, vi } from "vitest";
import { apiRequest, ApiError } from "../src/services/api";

describe("apiRequest", () => {
  it("turns backend error details into ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ detail: "邮箱或密码错误" }), {
          status: 401,
          headers: { "Content-Type": "application/json" },
        }),
      ),
    );

    await expect(apiRequest("/api/auth/me")).rejects.toEqual(
      new ApiError("邮箱或密码错误", 401),
    );
  });
});
```

- [ ] **Step 2: Configure dependencies and run the test to verify failure**

```json
{
  "name": "astra-chat-frontend",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite --host 0.0.0.0",
    "build": "vue-tsc -b && vite build",
    "typecheck": "vue-tsc -b",
    "test": "vitest run",
    "test:watch": "vitest"
  },
  "dependencies": {
    "highlight.js": "^11.11.1",
    "lucide-vue-next": "^0.468.0",
    "markdown-it": "^14.1.0",
    "pinia": "^2.3.0",
    "vue": "^3.5.13",
    "vue-router": "^4.5.0"
  },
  "devDependencies": {
    "@types/markdown-it": "^14.1.2",
    "@vitejs/plugin-vue": "^5.2.1",
    "@vue/test-utils": "^2.4.6",
    "jsdom": "^25.0.1",
    "typescript": "~5.7.2",
    "vite": "^6.0.5",
    "vitest": "^2.1.8",
    "vue-tsc": "^2.2.0"
  }
}
```

Run: `npm install --prefix frontend; npm test --prefix frontend`

Expected: FAIL because `src/services/api.ts` does not exist. Use `npm install` output to generate and commit `package-lock.json`.

- [ ] **Step 3: Implement typed API and auth store**

```typescript
// frontend/src/services/api.ts
export class ApiError extends Error {
  constructor(
    message: string,
    public readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function apiRequest<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const response = await fetch(path, {
    credentials: "include",
    ...init,
    headers: {
      ...(init.body instanceof FormData
        ? {}
        : { "Content-Type": "application/json" }),
      ...init.headers,
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new ApiError(body.detail ?? "请求失败，请稍后重试", response.status);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}
```

Define exact API types matching backend schemas, including ISO timestamp strings and citation objects.

`useAuthStore` must expose:

```typescript
interface AuthState {
  user: User | null;
  initialized: boolean;
  loading: boolean;
  bootstrap(): Promise<void>;
  login(email: string, password: string): Promise<void>;
  register(
    email: string,
    displayName: string,
    password: string,
  ): Promise<void>;
  logout(): Promise<void>;
}
```

On bootstrap, call `/api/auth/me`; a 401 sets user to null without showing an error toast. Other errors remain retryable.

- [ ] **Step 4: Implement router, app shell, auth screen, and visual tokens**

- Router guard awaits `bootstrap()` once. Unauthenticated users go to `/login`; authenticated users on `/login` go to `/`.
- Auth screen uses a centered card with brand mark, login/register tab controls, inline field errors, loading state, show-password control, and a link-style switch between login and registration.
- Use the display name field only on registration. Validate email client-side and password length 8.
- `ChatView.vue` is a temporary authenticated shell at this stage; Task 11 replaces its interior.
- `main.css` defines CSS variables for light/dark surfaces, text hierarchy, blue accent, borders, radii, shadows, spacing, and reduced-motion support.
- Import Inter-like local system font stacks; do not make network font requests.
- `App.vue` owns a small global toast region and `<RouterView>`.
- `vite.config.ts` proxies `/api` and `/health` to `http://localhost:8000`.

- [ ] **Step 5: Run tests, typecheck, build, and commit**

```powershell
npm test --prefix frontend
npm run typecheck --prefix frontend
npm run build --prefix frontend
```

Expected: Vitest 1 test passes, typecheck passes, Vite build completes.

```bash
git add frontend
git commit -m "feat: add Vue authentication experience"
```

---

### Task 11: Conversation Sidebar, Search, and History State

**Files:**
- Create: `frontend/src/stores/chat.ts`
- Create: `frontend/src/components/AppSidebar.vue`
- Create: `frontend/src/components/ConversationItem.vue`
- Create: `frontend/src/components/WelcomeScreen.vue`
- Create: `frontend/src/components/ConfirmDialog.vue`
- Create: `frontend/src/components/UserMenu.vue`
- Create: `frontend/tests/chat-store.spec.ts`
- Modify: `frontend/src/views/ChatView.vue`
- Modify: `frontend/src/router/index.ts`
- Modify: `frontend/src/styles/main.css`

**Interfaces:**
- Consumes: conversation REST endpoints, auth store, global toast state.
- Produces: `useChatStore` with conversation list, current conversation, message list, search query, loading flags, and CRUD actions; responsive sidebar shell.

- [ ] **Step 1: Write failing conversation-store tests**

```typescript
// frontend/tests/chat-store.spec.ts
import { beforeEach, describe, expect, it, vi } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useChatStore } from "../src/stores/chat";

describe("chat store", () => {
  beforeEach(() => {
    setActivePinia(createPinia());
    vi.restoreAllMocks();
  });

  it("removes a conversation only after delete succeeds", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValueOnce(new Response(null, { status: 204 })),
    );
    const store = useChatStore();
    store.conversations = [
      {
        id: "c1",
        title: "待删除",
        last_message_at: null,
        created_at: "2026-01-01T00:00:00",
        updated_at: "2026-01-01T00:00:00",
      },
    ];

    await store.deleteConversation("c1");

    expect(store.conversations).toEqual([]);
  });
});
```

- [ ] **Step 2: Run test and verify failure**

Run: `npm test --prefix frontend -- chat-store.spec.ts`

Expected: FAIL because `chat.ts` does not exist.

- [ ] **Step 3: Implement the chat store and API actions**

Define:

```typescript
interface ChatState {
  conversations: Conversation[];
  current: Conversation | null;
  messages: Message[];
  searchQuery: string;
  nextCursor: string | null;
  loadingConversations: boolean;
  loadingMessages: boolean;
  loadConversations(reset?: boolean): Promise<void>;
  createConversation(title?: string): Promise<Conversation>;
  selectConversation(id: string): Promise<void>;
  renameConversation(id: string, title: string): Promise<void>;
  deleteConversation(id: string): Promise<void>;
  clearCurrent(): void;
}
```

- Debounce search in the sidebar by 250 ms.
- Group conversations by `last_message_at ?? created_at`: today, previous 7 days, previous 30 days, older.
- Create inserts at the top and routes to `/c/:id`.
- Rename updates locally after a successful PATCH.
- Delete updates locally after a successful DELETE, then routes to `/` when deleting the open conversation.
- 401 responses clear the auth store and route to `/login`.

- [ ] **Step 4: Build the responsive shell**

- Add route `/c/:conversationId` using the existing `ChatView`.
- Sidebar header: circular brand mark, product name, collapse control, and new-chat action.
- Sidebar body: search field, grouped history, empty state, and per-item context actions for rename/delete.
- Footer: user avatar with initials, display name, theme action placeholder, settings placeholder, logout.
- Desktop collapsed mode shows only icons and tooltips.
- Mobile below 900 px uses a slide-in fixed drawer, backdrop, and focus-trapping dialog semantics.
- Welcome screen contains a concise greeting and four suggestion cards passed as props, with hover/focus styles.
- Confirm dialog is keyboard accessible, traps focus, closes on Escape, and labels destructive confirmation clearly.

- [ ] **Step 5: Run checks and commit**

```powershell
npm test --prefix frontend
npm run typecheck --prefix frontend
npm run build --prefix frontend
```

Expected: all commands pass.

```bash
git add frontend
git commit -m "feat: add persistent conversation sidebar"
```

---

### Task 12: SSE Composer, Streaming Messages, Stop, and Regenerate

**Files:**
- Create: `frontend/src/services/stream.ts`
- Create: `frontend/src/components/ChatComposer.vue`
- Create: `frontend/src/components/MessageList.vue`
- Create: `frontend/src/components/MessageBubble.vue`
- Create: `frontend/src/components/MarkdownContent.vue`
- Create: `frontend/src/components/TypingIndicator.vue`
- Create: `frontend/tests/stream.spec.ts`
- Modify: `frontend/src/stores/chat.ts`
- Modify: `frontend/src/views/ChatView.vue`
- Modify: `frontend/src/types/api.ts`
- Modify: `frontend/src/styles/main.css`

**Interfaces:**
- Consumes: message list and stream/cancel/regenerate endpoints.
- Produces: `parseSseBlock`, `streamChat`, full message UI, composer keyboard behavior, stop and regenerate actions.

```typescript
export type StreamEventName = "meta" | "delta" | "done" | "error";

export interface StreamHandlers {
  onMeta(payload: StreamMeta): void;
  onDelta(payload: { content: string }): void;
  onDone(payload: StreamDone): void;
  onError(payload: StreamError): void;
}
```

- [ ] **Step 1: Write failing SSE parser tests**

```typescript
// frontend/tests/stream.spec.ts
import { describe, expect, it } from "vitest";
import { parseSseBlock } from "../src/services/stream";

describe("parseSseBlock", () => {
  it("parses a multi-line JSON delta event", () => {
    const parsed = parseSseBlock(
      'event: delta\ndata: {"content":"你好"}',
    );
    expect(parsed).toEqual({
      event: "delta",
      data: { content: "你好" },
    });
  });

  it("returns null for comments and malformed data", () => {
    expect(parseSseBlock(": keep-alive")).toBeNull();
    expect(parseSseBlock("event: delta\ndata: nope")).toBeNull();
  });
});
```

- [ ] **Step 2: Run test and verify failure**

Run: `npm test --prefix frontend -- stream.spec.ts`

Expected: FAIL because `src/services/stream.ts` does not exist.

- [ ] **Step 3: Implement the SSE client**

`streamChat(path, body, handlers, signal)` must:

- Use `fetch` with `credentials: "include"`, JSON method POST, `Accept: text/event-stream`, and the caller's `AbortSignal`.
- Throw `ApiError` before reading when the response is not OK.
- Read `response.body` through `TextDecoder`, retain incomplete buffers, and split events on `\n\n` while tolerating `\r\n`.
- Parse multiple `data:` lines by joining them with `\n`.
- Ignore comments and malformed JSON rather than crashing the stream.
- Dispatch known events only and reject unknown event names harmlessly.
- Flush one final complete block when the stream ends without a trailing blank line.

Use `parseSseBlock(block): { event: StreamEventName; data: unknown } | null` as the pure tested unit.

- [ ] **Step 4: Integrate streaming into the chat store and message UI**

Extend `useChatStore` with:

```typescript
interface StreamingState {
  isStreaming: boolean;
  streamId: string | null;
  abortController: AbortController | null;
  streamingAssistantId: string | null;
  sendMessage(content: string): Promise<void>;
  stopStreaming(): Promise<void>;
  regenerateLast(): Promise<void>;
}
```

Behavior:

- Optimistically append a local user message and a pending assistant placeholder.
- Use the `meta` event to replace temporary IDs and attach citations.
- Append every `delta.content`.
- On `done`, mark the assistant message completed or stopped and refresh conversations.
- On `error`, mark failed, display the safe message, and expose a retry action when `retryable`.
- `stopStreaming` sends cancellation with the stream ID if known, then aborts the fetch; a deliberate abort is not shown as an error.
- `regenerateLast` uses the dedicated endpoint and replaces the trailing assistant placeholder without duplicating the user message.
- Editing a user message opens an inline textarea on that message. Saving first stops any active stream, truncates local messages after the edited turn, and sends the revised text through the normal stream endpoint so no duplicated stale branch remains on screen.
- If sending from the welcome state, create a conversation first and route to `/c/:id`.
- Prevent sending an empty or whitespace-only message and prevent concurrent streams.

Composer requirements:

- Textarea auto-grows from one to eight rows.
- Enter sends; Shift+Enter inserts a newline; an IME composition event must not accidentally send.
- Send button becomes a labeled stop button while streaming.
- Include an attachment icon mount point for Task 13, keyboard hint text, and disabled visual states.

Message requirements:

- User messages align right with a subtle filled surface.
- Assistant messages align left, use wider text, and show a branded avatar.
- Markdown renders headings, lists, tables, links, inline code, fenced code, and blockquotes.
- Raw HTML remains disabled. Links open with `rel="noopener noreferrer"`.
- Code blocks include language label, syntax highlighting, and a copy action with success feedback.
- Copy-message and regenerate actions are hover/focus visible and remain keyboard accessible.
- An animated three-dot indicator appears until the first delta, but stops animating under `prefers-reduced-motion`.
- The message list auto-scrolls only when the user is already near the bottom.

- [ ] **Step 5: Run checks and commit**

```powershell
npm test --prefix frontend
npm run typecheck --prefix frontend
npm run build --prefix frontend
```

Expected: SSE tests pass, typecheck passes, build completes.

```bash
git add frontend
git commit -m "feat: add streaming chat interface"
```

---

### Task 13: Attachment UX, Citation Cards, Theme, and Responsive Polish

**Files:**
- Create: `frontend/src/stores/theme.ts`
- Create: `frontend/src/stores/toast.ts`
- Create: `frontend/src/components/AttachmentChip.vue`
- Create: `frontend/src/components/CitationList.vue`
- Create: `frontend/tests/theme.spec.ts`
- Modify: `frontend/src/components/ChatComposer.vue`
- Modify: `frontend/src/components/MessageBubble.vue`
- Modify: `frontend/src/components/AppSidebar.vue`
- Modify: `frontend/src/components/UserMenu.vue`
- Modify: `frontend/src/stores/chat.ts`
- Modify: `frontend/src/views/ChatView.vue`
- Modify: `frontend/src/styles/main.css`

**Interfaces:**
- Consumes: attachment upload/list/content/delete endpoints and stream citation metadata.
- Produces: file picker, drag/drop, upload progress state, processing polling, image preview, citation disclosure, theme persistence, and final responsive styling.

- [ ] **Step 1: Write a failing theme test**

```typescript
// frontend/tests/theme.spec.ts
import { beforeEach, describe, expect, it } from "vitest";
import { createPinia, setActivePinia } from "pinia";
import { useThemeStore } from "../src/stores/theme";

describe("theme store", () => {
  beforeEach(() => {
    localStorage.clear();
    document.documentElement.removeAttribute("data-theme");
    setActivePinia(createPinia());
  });

  it("persists and applies the selected theme", () => {
    const store = useThemeStore();
    store.setTheme("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(localStorage.getItem("astra-theme")).toBe("dark");
  });
});
```

- [ ] **Step 2: Run test and verify failure**

Run: `npm test --prefix frontend -- theme.spec.ts`

Expected: FAIL because `theme.ts` does not exist.

- [ ] **Step 3: Implement theme and toast stores**

- Theme values are exactly `light`, `dark`, and `system`; resolve `system` via `matchMedia("(prefers-color-scheme: dark)")`.
- Persist `astra-theme`; react to system changes only while mode is `system`.
- Apply `data-theme="dark"` or `data-theme="light"` to the root HTML element.
- Initialize theme before mounting Vue to prevent a flash.
- Toast store supports success, info, and error variants, manual dismissal, and a maximum of four visible messages.

- [ ] **Step 4: Implement attachment and citation interactions**

Chat store additions:

```typescript
interface AttachmentState {
  attachments: Attachment[];
  uploadingCount: number;
  uploadAttachment(file: File): Promise<void>;
  loadAttachments(conversationId: string): Promise<void>;
  deleteAttachment(id: string): Promise<void>;
  pollProcessingAttachments(conversationId: string): void;
  stopAttachmentPolling(): void;
}
```

- Validate allowed file extensions and 20 MB in the browser before upload, while treating the server as authoritative.
- Upload uses `FormData` to `/api/conversations/{id}/attachments`; do not set a manual content type boundary.
- If no conversation is open during first-message upload, create one, route to it, then upload.
- Show chips above the composer with file icon, display name, status, remove control, and accessible progress text.
- Poll conversation attachments every 1.5 seconds only while any document is `uploaded` or `processing`; stop on ready/failed, unmount, conversation change, or 5-minute timeout.
- Failed documents show a retry instruction to delete and re-upload; no fake retry endpoint is introduced.
- Images render through `/api/attachments/{id}/content` in a bounded preview card and open full size in a new tab.
- Citation list displays `[n]`, filename, score indicator without exposing raw decimals, and a disclosure containing the excerpt.
- Citations received in `meta` attach to the pending assistant message and later appear in historical message responses.

- [ ] **Step 5: Finish interaction and responsive styling**

- Add visible drag-over treatment on the composer; prevent the browser from opening dropped files.
- Add theme toggle to sidebar/user menu with icon and accessible label.
- Add a settings dialog reachable from the user menu. It shows the signed-in display name/email, a safe model label, theme controls, and supported-file information. The dialog is keyboard accessible and has no fake save action.
- Add global reduced-motion rules, focus-visible rings, high-contrast error text, and scrollbar styling.
- Ensure sidebar, welcome cards, conversation title, messages, composer, and citation disclosures work at 360 px, 768 px, and desktop widths.
- Use `100dvh`, safe-area padding, sticky composer bounds, and no horizontal page overflow.
- Keep one restrained accent color, neutral surfaces, and only subtle shadows; avoid gradients except the small brand mark.
- Verify the auth screen and chat shell in both themes at desktop and mobile sizes with browser screenshots.

Run:

```powershell
npm test --prefix frontend
npm run typecheck --prefix frontend
npm run build --prefix frontend
```

Expected: all pass.

```bash
git add frontend
git commit -m "feat: add attachments citations and themes"
```

---

### Task 14: Production Frontend Container and Full Compose Integration

**Files:**
- Create: `frontend/Dockerfile`
- Create: `frontend/nginx.conf`
- Create: `frontend/.dockerignore`
- Modify: `frontend/package.json`
- Modify: `compose.yml`
- Create: `README.md`

- [ ] **Step 1: Add a failing container configuration check**

Run the current complete stack check:

```powershell
Copy-Item .env.example .env -Force
$docker = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin\docker.exe"
& $docker compose config --quiet
```

Expected before this task: Compose is valid but has no `frontend` service, so the subsequent `& $docker compose config --services` check fails to find `frontend`.

```powershell
$services = & $docker compose config --services
if ($services -notcontains "frontend") { throw "frontend service missing" }
```

- [ ] **Step 2: Implement multi-stage frontend image and Nginx proxy**

```dockerfile
# frontend/Dockerfile
FROM node:24-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
```

```nginx
# frontend/nginx.conf
server {
    listen 80;
    server_name _;
    root /usr/share/nginx/html;
    index index.html;

    location /api/ {
        proxy_pass http://backend:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_buffering off;
        proxy_read_timeout 3600s;
    }

    location /health/ {
        proxy_pass http://backend:8000;
    }

    location / {
        try_files $uri $uri/ /index.html;
    }

    location ~* \.(js|css|svg|woff2?)$ {
        expires 7d;
        add_header Cache-Control "public, immutable";
        try_files $uri =404;
    }
}
```

- [ ] **Step 3: Add the frontend service to Compose**

```yaml
  frontend:
    build:
      context: ./frontend
    restart: unless-stopped
    ports:
      - "${FRONTEND_PORT:-8080}:80"
    depends_on:
      backend:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - wget
        - --spider
        - -q
        - http://localhost/
      interval: 5s
      timeout: 3s
      retries: 20
```

Update `.dockerignore` to exclude `node_modules`, `dist`, `test-results`, and `playwright-report`.

- [ ] **Step 4: Build and start the complete stack with deterministic model mode**

```powershell
$env:DEEPSEEK_MOCK = "true"
$docker = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin\docker.exe"
& $docker compose up -d --build
& $docker compose ps
```

Expected service states:

- `mysql`, `redis`, `minio`, `backend`, and `frontend` are healthy.
- `worker` is running.
- `http://localhost:8080/health/ready` returns 200 through Nginx.
- `http://localhost:8080` serves the SPA.

Inspect logs with `& $docker compose logs --tail=100 backend worker` if a dependency is not healthy.

- [ ] **Step 5: Perform first browser smoke test and commit**

Use Playwright to open `http://localhost:8080`, register a unique account, send `你好`, verify the deterministic streamed response, reload, and verify the conversation remains. Capture desktop and mobile screenshots.

```bash
git add compose.yml frontend/Dockerfile frontend/nginx.conf frontend/.dockerignore frontend/package.json frontend/package-lock.json README.md
git commit -m "feat: containerize the complete application stack"
```

---

### Task 15: Playwright Acceptance Tests, Documentation, and Final Verification

**Files:**
- Create: `frontend/playwright.config.ts`
- Create: `frontend/e2e/auth-chat.spec.ts`
- Create: `frontend/e2e/mobile.spec.ts`
- Modify: `frontend/package.json`
- Modify: `README.md`
- Modify: `compose.yml` only if health or startup defects are found
- Test: `frontend/e2e/*.spec.ts`

- [ ] **Step 1: Add failing Playwright checks**

```typescript
// frontend/e2e/auth-chat.spec.ts
import { expect, test } from "@playwright/test";

test("register, stream a reply, and recover history", async ({ page }) => {
  const email = `e2e-${Date.now()}@example.com`;
  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);

  await page.getByRole("button", { name: "注册" }).click();
  await page.getByLabel("邮箱").fill(email);
  await page.getByLabel("昵称").fill("测试用户");
  await page.getByLabel("密码").fill("correct-horse-battery");
  await page.getByRole("button", { name: "创建账号" }).click();

  await expect(page.getByText("今天有什么可以帮你？")).toBeVisible();
  await page.getByLabel("向 Agent 提问").fill("你好");
  await page.getByLabel("发送消息").click();
  await expect(page.getByText("这是本地演示回复。")).toBeVisible();

  await page.reload();
  await expect(page.getByText("你好")).toBeVisible();
  await expect(page.getByText("这是本地演示回复。")).toBeVisible();
});
```

```typescript
// frontend/e2e/mobile.spec.ts
import { expect, test } from "@playwright/test";

test.use({ viewport: { width: 390, height: 844 } });

test("mobile navigation and composer are usable", async ({ page }) => {
  const email = `mobile-${Date.now()}@example.com`;
  await page.goto("/login");
  await page.getByRole("button", { name: "注册" }).click();
  await page.getByLabel("邮箱").fill(email);
  await page.getByLabel("昵称").fill("移动用户");
  await page.getByLabel("密码").fill("correct-horse-battery");
  await page.getByRole("button", { name: "创建账号" }).click();
  await expect(page.getByLabel("向 Agent 提问")).toBeVisible();
  await page.getByRole("button", { name: "打开侧栏" }).click();
  await expect(page.getByRole("navigation")).toBeVisible();
});
```

```typescript
// frontend/playwright.config.ts
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  retries: 0,
  reporter: [["list"], ["html", { open: "never" }]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:8080",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
  ],
});
```

- [ ] **Step 2: Run the E2E baseline**

```powershell
npm install --prefix frontend -D @playwright/test@^1.55.0
npm pkg set scripts.test:e2e="playwright test" --prefix frontend
npm run test:e2e --prefix frontend
```

Expected: either both flows pass on the first run, or the report identifies a real missing accessible label, mobile trigger, or persistence defect. Fix concrete behavior defects and rerun; do not weaken assertions or add arbitrary waits.

- [ ] **Step 3: Add attachment acceptance coverage**

Add a test that logs in, creates a conversation, uploads a Markdown file containing `项目代号是北极星`, waits for the chip to show `可提问`, sends `北极星项目代号是什么？`, and verifies:

- The streamed assistant response becomes visible.
- A citation control containing `project.md` is visible.
- Expanding it shows the excerpt.
- Refreshing the page restores the attachment and citation display.

- [ ] **Step 4: Write final README and run the full verification matrix**

README must include:

- Product summary and screenshots.
- Architecture diagram using a concise Mermaid block.
- Exact prerequisites and Docker Desktop CLI fallback.
- `Copy-Item .env.example .env` and the need to set `DEEPSEEK_API_KEY`.
- `docker compose up -d --build`.
- URLs for app, OpenAPI, MinIO console.
- Local backend and frontend development commands.
- First-run account instructions (register in the UI).
- Supported files and size limit.
- Mock mode `DEEPSEEK_MOCK=true` for demos and automated tests.
- Persistence volumes and reset instructions that identify the exact project volumes before any removal.
- Troubleshooting for Docker daemon not running, MinIO credentials, MySQL port conflicts, no model key, and 401 cookies.
- Test commands and where Playwright reports are written.

Run:

```powershell
$env:DEEPSEEK_MOCK = "true"
$docker = "$env:LOCALAPPDATA\Programs\DockerDesktop\resources\bin\docker.exe"
python -m pytest backend/tests -v
npm test --prefix frontend
npm run typecheck --prefix frontend
npm run build --prefix frontend
& $docker compose config --quiet
& $docker compose up -d --build
npm run test:e2e --prefix frontend
& $docker compose ps
```

Expected:

- All pytest and Vitest tests pass.
- TypeScript typecheck and production build pass.
- Compose configuration validates.
- Core containers are healthy and the app endpoint responds.
- Both Playwright projects pass.

Inspect at least one desktop and one mobile screenshot using an image viewer. Fix clipping, overflow, weak contrast, oversized empty space, or inaccessible controls before the final commit.

- [ ] **Step 5: Commit final evidence**

```bash
git add frontend/e2e frontend/playwright.config.ts frontend/package.json frontend/package-lock.json README.md
git commit -m "test: verify conversational agent end to end"
```

Final handoff must report the Git status, exact service URLs, whether real DeepSeek was exercised, and any remaining configuration the user must supply.
