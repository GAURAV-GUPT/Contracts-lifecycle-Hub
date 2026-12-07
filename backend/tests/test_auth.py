def test_login_returns_token_and_me_returns_profile(client, users, auth):
    r = client.get("/api/auth/me", headers=auth("legal"))
    assert r.status_code == 200
    assert r.json()["email"] == "legal@example.com"
    assert r.json()["role"] == "legal"


def test_wrong_password_is_rejected(client, users):
    r = client.post("/api/auth/token", data={"username": "legal@example.com", "password": "nope"})
    assert r.status_code == 401


def test_protected_endpoint_requires_token(client):
    assert client.get("/api/contracts").status_code == 401


def test_garbage_token_is_rejected(client):
    r = client.get("/api/contracts", headers={"Authorization": "Bearer not-a-jwt"})
    assert r.status_code == 401


def test_only_admin_can_create_users(client, auth):
    payload = {"email": "new@example.com", "full_name": "New User", "role": "requester", "password": "s3cret!!"}
    assert client.post("/api/users", json=payload, headers=auth("requester")).status_code == 403

    r = client.post("/api/users", json=payload, headers=auth("admin"))
    assert r.status_code == 201
    assert "password" not in r.json() and "hashed_password" not in r.json()

    login = client.post("/api/auth/token", data={"username": "new@example.com", "password": "s3cret!!"})
    assert login.status_code == 200


def test_duplicate_email_rejected(client, auth):
    payload = {"email": "legal@example.com", "full_name": "Dup", "role": "legal", "password": "s3cret!!"}
    assert client.post("/api/users", json=payload, headers=auth("admin")).status_code == 409


def test_healthz_is_public(client):
    assert client.get("/healthz").json() == {"status": "ok"}
