def test_register_logout_and_login(client):
    payload = {
        "email": "Alice@Example.com",
        "display_name": "Alice",
        "password": "correct-horse-battery",
    }

    registered = client.post("/api/auth/register", json=payload)
    assert registered.status_code == 201
    assert registered.json()["email"] == "alice@example.com"
    assert "astra_session" in client.cookies

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["display_name"] == "Alice"

    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401

    logged_in = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": payload["password"]},
    )
    assert logged_in.status_code == 200
    assert client.get("/api/auth/me").status_code == 200


def test_login_rejects_bad_password_without_enumerating_account(client):
    response = client.post(
        "/api/auth/login",
        json={"email": "missing@example.com", "password": "wrong-password"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "邮箱或密码错误"
