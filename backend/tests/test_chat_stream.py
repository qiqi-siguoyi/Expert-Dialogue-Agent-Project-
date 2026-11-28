from tests.helpers import register_and_approve_user


def test_stream_persists_messages_and_emits_sse(client):
    register_and_approve_user(client, "stream@example.com", "Stream")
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


def test_quota_exhaustion_prevents_upstream_call(client):
    register_and_approve_user(client, "quota@example.com", "Quota")
    conversation_id = client.post("/api/conversations", json={}).json()["id"]
    client.post("/api/auth/logout")
    client.post(
        "/api/auth/login",
        json={
            "email": "root@example.com",
            "password": "correct-horse-battery",
        },
    )
    assert (
        client.patch(
            f"/api/admin/conversations/{conversation_id}/token-limit",
            json={"token_limit": 1},
        ).status_code
        == 200
    )
    client.post("/api/auth/logout")
    client.post(
        "/api/auth/login",
        json={
            "email": "quota@example.com",
            "password": "correct-horse-battery",
        },
    )

    model = client.app.state.model
    before = len(model.calls)
    response = client.post(
        f"/api/conversations/{conversation_id}/messages/stream",
        json={"content": "不会发送"},
    )

    assert response.status_code == 200
    assert "conversation_quota_exhausted" in response.text
    assert len(model.calls) == before
