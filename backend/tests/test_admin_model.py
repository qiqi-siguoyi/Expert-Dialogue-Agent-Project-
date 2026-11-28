from tests.helpers import login_admin


def test_model_config_never_returns_plaintext_key(client):
    login_admin(client)
    saved = client.put(
        "/api/admin/model",
        json={
            "base_url": "https://model.example/v1",
            "api_key": "sk-live-secret",
            "context_token_limit": 32000,
        },
    )
    assert saved.status_code == 200
    assert saved.json()["model_name"] == "4.1flash"
    assert "sk-live-secret" not in saved.text

    loaded = client.get("/api/admin/model")
    assert loaded.status_code == 200
    assert "sk-live-secret" not in loaded.text
    assert loaded.json()["api_key_hint"].endswith("cret")


def test_usage_settings_are_validated_and_audited(client):
    login_admin(client)
    response = client.put(
        "/api/admin/settings",
        json={
            "default_conversation_token_limit": 600000,
            "recent_token_budget": 14000,
            "summary_token_budget": 4000,
            "output_token_reserve": 3000,
            "warning_threshold": 75,
            "tool_timeout_seconds": 30,
            "max_tool_rounds": 6,
        },
    )
    assert response.status_code == 200
    assert response.json()["default_conversation_token_limit"] == 600000

    logs = client.get("/api/admin/audit-logs").json()["items"]
    assert "usage_settings_updated" in {item["action"] for item in logs}


def test_usage_summary_includes_chat_events(client):
    from tests.helpers import register_and_approve_user

    register_and_approve_user(client, "usage@example.com", "Usage")
    conversation_id = client.post("/api/conversations", json={}).json()["id"]
    response = client.post(
        f"/api/conversations/{conversation_id}/messages/stream",
        json={"content": "记录用量"},
    )
    assert response.status_code == 200

    client.post("/api/auth/logout")
    login_admin(client)
    summary = client.get("/api/admin/usage/summary")
    events = client.get("/api/admin/usage/events")

    assert summary.status_code == 200
    assert summary.json()["total_tokens"] > 0
    assert summary.json()["by_purpose"][0]["label"] == "chat"
    assert events.status_code == 200
    assert events.json()["items"][0]["purpose"] == "chat"
