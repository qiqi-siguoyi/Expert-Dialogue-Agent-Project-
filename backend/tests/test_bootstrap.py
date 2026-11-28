import pytest
from sqlalchemy import func, select

from app.core.config import Settings
from app.models import User
from app.services.bootstrap import ensure_bootstrap_admin


@pytest.mark.asyncio
async def test_bootstrap_creates_one_admin_and_does_not_overwrite(
    isolated_sessionmaker,
):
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
            select(func.count())
            .select_from(User)
            .where(User.role == "admin")
        )

    assert first is not None
    assert second is None
    assert count == 1


@pytest.mark.asyncio
async def test_bootstrap_refuses_to_elevate_existing_user(
    isolated_sessionmaker,
):
    settings = Settings(
        environment="test",
        bootstrap_admin_email="existing@example.com",
        bootstrap_admin_password="correct-horse-battery",
    )
    async with isolated_sessionmaker() as session:
        session.add(
            User(
                email="existing@example.com",
                display_name="Existing",
                password_hash="not-used",
            )
        )
        await session.commit()

        with pytest.raises(RuntimeError, match="refusing to elevate"):
            await ensure_bootstrap_admin(session, settings)
