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
