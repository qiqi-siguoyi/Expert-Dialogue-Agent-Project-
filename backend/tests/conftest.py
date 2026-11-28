from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from fakeredis.aioredis import FakeRedis
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.main import create_app
from app.models import Base
from app.services.model import MockChatModel
from tests.fakes import FakeDocumentQueue, FakeObjectStorage


@pytest.fixture
def test_settings(tmp_path) -> Settings:
    return Settings(
        environment="test",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
        redis_url="redis://unused:6379/0",
        session_secret="test-session-secret-at-least-32-bytes",
        bootstrap_admin_email="root@example.com",
        bootstrap_admin_password="correct-horse-battery",
        bootstrap_admin_display_name="Root",
        auto_create_tables=True,
    )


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
    from httpx import ASGITransport, AsyncClient

    async with rag_app.router.lifespan_context(rag_app):
        async with AsyncClient(
            transport=ASGITransport(app=rag_app),
            base_url="http://test",
        ) as client:
            yield client


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    fake_redis = FakeRedis(decode_responses=True)
    storage = FakeObjectStorage()
    document_queue = FakeDocumentQueue()
    app = create_app(
        test_settings,
        redis_client=fake_redis,
        model_client=MockChatModel(),
        storage=storage,
        document_queue=document_queue,
    )
    with TestClient(app) as test_client:
        yield test_client
