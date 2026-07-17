import pytest

pytestmark = pytest.mark.asyncio


async def _signup_and_get_token(client, org_name, email, password="supersecret123"):
    resp = await client.post("/api/auth/signup", json={
        "organization_name": org_name,
        "email": email,
        "password": password,
    })
    return resp.json()["access_token"]


async def test_users_cannot_see_other_orgs_users(client):
    token_a = await _signup_and_get_token(client, "OrgA Inc", "owner@orga.com")
    token_b = await _signup_and_get_token(client, "OrgB Inc", "owner@orgb.com")

    resp_a = await client.get("/api/users", headers={"Authorization": f"Bearer {token_a}"})
    resp_b = await client.get("/api/users", headers={"Authorization": f"Bearer {token_b}"})

    emails_a = {u["email"] for u in resp_a.json()}
    emails_b = {u["email"] for u in resp_b.json()}

    assert emails_a == {"owner@orga.com"}
    assert emails_b == {"owner@orgb.com"}
    # Cross-contamination check
    assert "owner@orgb.com" not in emails_a
    assert "owner@orga.com" not in emails_b


async def test_project_created_in_org_a_invisible_to_org_b(client):
    token_a = await _signup_and_get_token(client, "Tenant A", "owner@tenanta.com")
    token_b = await _signup_and_get_token(client, "Tenant B", "owner@tenantb.com")

    create_resp = await client.post(
        "/api/projects",
        json={"name": "Secret Project A", "description": "confidential"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    assert create_resp.status_code == 201
    project_id = create_resp.json()["id"]

    # Org B lists projects -> must be empty, must NOT contain org A's project
    list_resp_b = await client.get("/api/projects", headers={"Authorization": f"Bearer {token_b}"})
    assert list_resp_b.json() == []

    # Org B tries to fetch org A's project directly BY ID -> must 404, not 200
    get_resp_b = await client.get(f"/api/projects/{project_id}", headers={"Authorization": f"Bearer {token_b}"})
    assert get_resp_b.status_code == 404

    # Org A can fetch its own project fine
    get_resp_a = await client.get(f"/api/projects/{project_id}", headers={"Authorization": f"Bearer {token_a}"})
    assert get_resp_a.status_code == 200
    assert get_resp_a.json()["name"] == "Secret Project A"


async def test_org_b_cannot_delete_org_a_project(client):
    token_a = await _signup_and_get_token(client, "Tenant X", "owner@tenantx.com")
    token_b = await _signup_and_get_token(client, "Tenant Y", "owner@tenanty.com")

    create_resp = await client.post(
        "/api/projects",
        json={"name": "X's project"},
        headers={"Authorization": f"Bearer {token_a}"},
    )
    project_id = create_resp.json()["id"]

    delete_resp = await client.delete(f"/api/projects/{project_id}", headers={"Authorization": f"Bearer {token_b}"})
    assert delete_resp.status_code == 404  # invisible, not even a 403

    # project still exists for org A
    get_resp = await client.get(f"/api/projects/{project_id}", headers={"Authorization": f"Bearer {token_a}"})
    assert get_resp.status_code == 200


async def test_same_email_can_exist_in_two_different_orgs(client):
    """email uniqueness is per-organization, not global."""
    resp_a = await client.post("/api/auth/signup", json={
        "organization_name": "First Org",
        "email": "shared@example.com",
        "password": "supersecret123",
    })
    resp_b = await client.post("/api/auth/signup", json={
        "organization_name": "Second Org",
        "email": "shared@example.com",
        "password": "supersecret123",
    })
    assert resp_a.status_code == 201
    assert resp_b.status_code == 201
