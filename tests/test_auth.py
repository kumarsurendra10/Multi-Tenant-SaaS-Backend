import pytest

pytestmark = pytest.mark.asyncio


async def test_signup_creates_org_and_owner(client):
    resp = await client.post("/api/auth/signup", json={
        "organization_name": "Acme Corp",
        "email": "founder@acme.com",
        "password": "supersecret123",
        "full_name": "Founder Acme",
    })
    assert resp.status_code == 201
    body = resp.json()
    assert "access_token" in body
    assert "refresh_token" in body


async def test_login_success(client):
    await client.post("/api/auth/signup", json={
        "organization_name": "Beta Inc",
        "email": "owner@beta.com",
        "password": "supersecret123",
    })
    resp = await client.post("/api/auth/login", json={
        "email": "owner@beta.com",
        "password": "supersecret123",
        "organization_slug": "beta-inc",
    })
    assert resp.status_code == 200
    assert "access_token" in resp.json()


async def test_login_wrong_password_fails(client):
    await client.post("/api/auth/signup", json={
        "organization_name": "Gamma LLC",
        "email": "owner@gamma.com",
        "password": "supersecret123",
    })
    resp = await client.post("/api/auth/login", json={
        "email": "owner@gamma.com",
        "password": "wrongpassword",
        "organization_slug": "gamma-llc",
    })
    assert resp.status_code == 401


async def test_refresh_token_flow(client):
    signup_resp = await client.post("/api/auth/signup", json={
        "organization_name": "Delta Co",
        "email": "owner@delta.com",
        "password": "supersecret123",
    })
    refresh_token = signup_resp.json()["refresh_token"]
    resp = await client.post("/api/auth/refresh", json={"refresh_token": refresh_token})
    assert resp.status_code == 200
    assert "access_token" in resp.json()


async def test_me_requires_auth(client):
    resp = await client.get("/api/users/me")
    assert resp.status_code == 401
