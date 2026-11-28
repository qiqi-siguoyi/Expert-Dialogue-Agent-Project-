from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from fakeredis.aioredis import FakeRedis

from app.core.config import Settings
from app.main import create_app
from app.services.model import MockChatModel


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
    app = create_app(
        test_settings,
        redis_client=fake_redis,
        model_client=MockChatModel(),
    )
    with TestClient(app) as test_client:
        yield test_client
