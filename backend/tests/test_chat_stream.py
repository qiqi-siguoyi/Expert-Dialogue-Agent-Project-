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
