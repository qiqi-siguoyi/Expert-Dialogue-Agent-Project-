import uuid

from tests.helpers import register_and_approve_user


def test_side_effect_confirmation_requires_same_conversation_owner(client):
    register_and_approve_user(client, "confirm@example.com", "Confirm")
    conversation_id = client.post("/api/conversations", json={}).json()["id"]

    response = client.post(
        (
            f"/api/conversations/{conversation_id}"
            f"/tool-confirmations/{uuid.uuid4()}"
        ),
        json={"approved": True},
    )
    assert response.status_code == 404
