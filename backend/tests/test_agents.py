import uuid

from tests.helpers import login_admin, register_and_approve_user


DEFAULT_AGENT_ID = uuid.UUID("00000000-0000-0000-0000-000000000041")


def test_conversation_requires_default_agent_id(client):
    register_and_approve_user(client, "agent@example.com", "Agent")
    conversation = client.post("/api/conversations", json={})
    assert conversation.status_code == 201
    assert uuid.UUID(conversation.json()["agent_id"]) == DEFAULT_AGENT_ID


def test_agent_assignment_requires_active_user(client):
    login_admin(client)
    expert = client.post(
        "/api/admin/agents",
        json={
            "name": "文案专家",
            "description": "擅长文案",
            "system_prompt": "你是文案专家。",
        },
    ).json()

    user = client.post(
        "/api/auth/register",
        json={
            "email": "writer@example.com",
            "display_name": "Writer",
            "password": "correct-horse-battery",
        },
    ).json()
    refused = client.put(
        f"/api/admin/agents/{expert['id']}/assignments",
        json={"user_ids": [user["id"]]},
    )
    assert refused.status_code == 409

    client.post(f"/api/admin/users/{user['id']}/approve")
    accepted = client.put(
        f"/api/admin/agents/{expert['id']}/assignments",
        json={"user_ids": [user["id"]]},
    )
    assert accepted.status_code == 200
    assert accepted.json()["user_ids"] == [user["id"]]


def test_available_agents_lists_default_and_assigned_expert(client):
    login_admin(client)
    expert = client.post(
        "/api/admin/agents",
        json={
            "name": "文案专家",
            "description": "擅长文案",
            "system_prompt": "你是文案专家。",
        },
    ).json()
    client.post("/api/auth/logout")
    user = register_and_approve_user(
        client,
        "available@example.com",
        "Available",
    )
    client.post("/api/auth/logout")
    login_admin(client)
    client.put(
        f"/api/admin/agents/{expert['id']}/assignments",
        json={"user_ids": [user["id"]]},
    )
    client.post("/api/auth/logout")
    client.post(
        "/api/auth/login",
        json={
            "email": "available@example.com",
            "password": "correct-horse-battery",
        },
    )

    response = client.get("/api/agents/available")
    assert response.status_code == 200
    assert response.json()["items"][0]["name"] == "琦琦"
    assert response.json()["items"][0]["kind"] == "default"
    assert {item["name"] for item in response.json()["items"]} == {
        "琦琦",
        "文案专家",
    }
