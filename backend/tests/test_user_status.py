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
