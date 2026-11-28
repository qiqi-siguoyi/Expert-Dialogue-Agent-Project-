from tests.helpers import register_and_approve_user


def test_txt_upload_is_private_and_enqueued(client):
    register_and_approve_user(client, "files@example.com", "Files")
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
    register_and_approve_user(client, "reject@example.com", "Reject")
    conversation_id = client.post("/api/conversations", json={}).json()["id"]
    response = client.post(
        f"/api/conversations/{conversation_id}/attachments",
        files={"file": ("script.exe", b"MZ", "application/octet-stream")},
    )
    assert response.status_code == 415


def test_upload_rejects_corrupt_image(client):
    register_and_approve_user(client, "bad-image@example.com", "Bad image")
    conversation_id = client.post("/api/conversations", json={}).json()["id"]
    response = client.post(
        f"/api/conversations/{conversation_id}/attachments",
        files={"file": ("broken.png", b"not-an-image", "image/png")},
    )
    assert response.status_code == 415
