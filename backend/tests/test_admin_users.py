from tests.helpers import login_admin


def test_admin_approves_rejects_and_disables_user(client):
    login_admin(client)
    registered = client.post(
        "/api/auth/register",
        json={
            "email": "review@example.com",
            "display_name": "Review",
            "password": "correct-horse-battery",
        },
    ).json()

    approved = client.post(
        f"/api/admin/users/{registered['id']}/approve"
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "active"

    disabled = client.post(
        f"/api/admin/users/{registered['id']}/disable"
    )
    assert disabled.status_code == 200
    assert disabled.json()["status"] == "disabled"

    enabled = client.post(
        f"/api/admin/users/{registered['id']}/enable"
    )
    assert enabled.status_code == 200
    assert enabled.json()["status"] == "active"

    logs = client.get("/api/admin/audit-logs").json()["items"]
    actions = {item["action"] for item in logs}
    assert {
        "user_approved",
        "user_disabled",
        "user_enabled",
    }.issubset(actions)
    filtered = client.get(
        "/api/admin/audit-logs",
        params={"action": "user_enabled"},
    )
    assert filtered.status_code == 200
    assert [item["action"] for item in filtered.json()["items"]] == [
        "user_enabled"
    ]


def test_rejected_user_can_resubmit_updated_profile(client):
    login_admin(client)
    user = client.post(
        "/api/auth/register",
        json={
            "email": "retry-admin@example.com",
            "display_name": "Old Name",
            "password": "correct-horse-battery",
        },
    ).json()
    rejected = client.post(
        f"/api/admin/users/{user['id']}/reject",
        json={"reason": "资料不完整"},
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"

    client.cookies.clear()
    resubmitted = client.post(
        "/api/auth/reapply",
        json={
            "email": "retry-admin@example.com",
            "current_password": "correct-horse-battery",
            "display_name": "New Name",
            "new_password": "correct-horse-battery-new",
        },
    )
    assert resubmitted.status_code == 200
    assert resubmitted.json()["status"] == "pending"
    assert resubmitted.json()["display_name"] == "New Name"


def test_last_admin_cannot_disable_self(client):
    login = login_admin(client)
    response = client.post(f"/api/admin/users/{login['id']}/disable")
    assert response.status_code == 409


def test_admin_user_filters_and_authorization(client):
    login_admin(client)
    client.post(
        "/api/auth/register",
        json={
            "email": "pending-filter@example.com",
            "display_name": "Pending Filter",
            "password": "correct-horse-battery",
        },
    )

    pending = client.get(
        "/api/admin/users",
        params={"status": "pending", "query": "filter"},
    )
    assert pending.status_code == 200
    assert pending.json()["total"] == 1
    assert [item["email"] for item in pending.json()["items"]] == [
        "pending-filter@example.com"
    ]

    client.cookies.clear()
    regular = client.post(
        "/api/auth/register",
        json={
            "email": "regular-admin-test@example.com",
            "display_name": "Regular",
            "password": "correct-horse-battery",
        },
    ).json()
    client.cookies.clear()
    login_admin(client)
    assert (
        client.post(f"/api/admin/users/{regular['id']}/approve").status_code
        == 200
    )
    client.post("/api/auth/logout")
    assert (
        client.post(
            "/api/auth/login",
            json={
                "email": "regular-admin-test@example.com",
                "password": "correct-horse-battery",
            },
        ).status_code
        == 200
    )
    assert client.get("/api/admin/users").status_code == 403
