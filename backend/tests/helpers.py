def login_admin(client):
    response = client.post(
        "/api/auth/login",
        json={
            "email": "root@example.com",
            "password": "correct-horse-battery",
        },
    )
    assert response.status_code == 200
    return response.json()


async def login_admin_async(client):
    response = await client.post(
        "/api/auth/login",
        json={
            "email": "root@example.com",
            "password": "correct-horse-battery",
        },
    )
    assert response.status_code == 200
    return response.json()


def register_and_approve_user(
    client,
    email: str,
    display_name: str = "User",
):
    login_admin(client)
    registered = client.post(
        "/api/auth/register",
        json={
            "email": email,
            "display_name": display_name,
            "password": "correct-horse-battery",
        },
    )
    assert registered.status_code == 201
    approved = client.post(
        f"/api/admin/users/{registered.json()['id']}/approve"
    )
    assert approved.status_code == 200
    client.post("/api/auth/logout")
    login = client.post(
        "/api/auth/login",
        json={
            "email": email,
            "password": "correct-horse-battery",
        },
    )
    assert login.status_code == 200
    return approved.json()


async def register_and_approve_user_async(
    client,
    email: str,
    display_name: str = "User",
):
    await login_admin_async(client)
    registered = await client.post(
        "/api/auth/register",
        json={
            "email": email,
            "display_name": display_name,
            "password": "correct-horse-battery",
        },
    )
    assert registered.status_code == 201
    approved = await client.post(
        f"/api/admin/users/{registered.json()['id']}/approve"
    )
    assert approved.status_code == 200
    await client.post("/api/auth/logout")
    login = await client.post(
        "/api/auth/login",
        json={
            "email": email,
            "password": "correct-horse-battery",
        },
    )
    assert login.status_code == 200
    return approved.json()
