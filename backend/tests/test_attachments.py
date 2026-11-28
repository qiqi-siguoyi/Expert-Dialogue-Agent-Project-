def test_txt_upload_is_private_and_enqueued(client):
    client.post(
        "/api/auth/register",
        json={
            "email": "files@example.com",
            "display_name": "Files",
            "password": "correct-horse-battery",
        },
    )
    conversation_id = client.post("/api/conversations", json={}).json()["id"]

    uploaded = client.post(
        f"/api/conversations/{conversation_id}/attachments",
        files={"file": ("notes.txt", b"hello document", "text/plain")},
    )

    assert uploaded.status_code == 201
    body = uploaded.json()
    assert body["status"] == "processing"
    assert body["kind"] == "document"
    assert "object_key" not in body
    assert client.app.state.document_queue.jobs[0].__str__() == body["id"]
    conversation_payload = str(client.get("/api/conversations").json())
    assert all(
        key not in conversation_payload
        for key in client.app.state.storage.objects
    )

    content = client.get(f"/api/attachments/{body['id']}/content")
    assert content.status_code == 200
    assert content.content == b"hello document"


def test_upload_rejects_unsupported_extension(client):
    client.post(
        "/api/auth/register",
        json={
            "email": "reject@example.com",
            "display_name": "Reject",
            "password": "correct-horse-battery",
        },
    )
    conversation_id = client.post("/api/conversations", json={}).json()["id"]
    response = client.post(
        f"/api/conversations/{conversation_id}/attachments",
        files={"file": ("script.exe", b"MZ", "application/octet-stream")},
    )
    assert response.status_code == 415


def test_upload_rejects_corrupt_image(client):
    client.post(
        "/api/auth/register",
        json={
            "email": "bad-image@example.com",
            "display_name": "Bad image",
            "password": "correct-horse-battery",
        },
    )
    conversation_id = client.post("/api/conversations", json={}).json()["id"]
    response = client.post(
        f"/api/conversations/{conversation_id}/attachments",
        files={"file": ("broken.png", b"not-an-image", "image/png")},
    )
    assert response.status_code == 415
