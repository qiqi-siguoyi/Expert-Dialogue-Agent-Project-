import pytest

from app.core.security import hash_password
from app.models import User


def test_registration_requires_approval(client):
    payload = {
        "email": "Alice@Example.com",
        "display_name": "Alice",
        "password": "correct-horse-battery",
    }

    registered = client.post("/api/auth/register", json=payload)
    assert registered.status_code == 201
    assert registered.json()["email"] == "alice@example.com"
    assert registered.json()["status"] == "pending"
    assert "astra_session" not in client.cookies
    assert "xiaowei_session" not in client.cookies

    refused = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": payload["password"]},
    )
    assert refused.status_code == 403
    assert refused.json()["detail"]["code"] == "registration_pending"


def test_login_rejects_bad_password_without_enumerating_account(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "missing@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "邮箱或密码错误"


@pytest.mark.asyncio
async def test_rejected_user_can_resubmit_profile(rag_app, rag_client):
    async with rag_app.state.sessionmaker() as session:
        session.add(
            User(
                email="retry@example.com",
                display_name="Old Name",
                password_hash=hash_password("correct-horse-battery"),
                status="rejected",
                status_reason="资料不完整",
            )
        )
        await session.commit()

    response = await rag_client.post(
        "/api/auth/reapply",
        json={
            "email": "retry@example.com",
            "current_password": "correct-horse-battery",
            "display_name": "New Name",
            "new_password": "correct-horse-battery-new",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    assert response.json()["display_name"] == "New Name"
    assert response.json()["status_reason"] is None
