import pytest

pytestmark = pytest.mark.asyncio


async def _signup(client, org_name, email, password="supersecret123"):
    resp = await client.post("/api/auth/signup", json={
        "organization_name": org_name, "email": email, "password": password,
    })
    return resp.json()["access_token"]


async def _login(client, email, slug, password="supersecret123"):
    resp = await client.post("/api/auth/login", json={
        "email": email, "password": password, "organization_slug": slug,
    })
    return resp.json()["access_token"]


async def test_owner_can_invite_member(client):
    owner_token = await _signup(client, "RBAC Org", "owner@rbac.com")
    resp = await client.post(
        "/api/users",
        json={"email": "member@rbac.com", "password": "supersecret123", "role": "member"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert resp.status_code == 201
    assert resp.json()["role"] == "member"


async def test_member_cannot_invite_users(client):
    owner_token = await _signup(client, "RBAC Org2", "owner@rbac2.com")
    await client.post(
        "/api/users",
        json={"email": "member@rbac2.com", "password": "supersecret123", "role": "member"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    member_token = await _login(client, "member@rbac2.com", "rbac-org2")

    resp = await client.post(
        "/api/users",
        json={"email": "another@rbac2.com", "password": "supersecret123", "role": "member"},
        headers={"Authorization": f"Bearer {member_token}"},
    )
    assert resp.status_code == 403


async def test_member_cannot_delete_project(client):
    owner_token = await _signup(client, "RBAC Org3", "owner@rbac3.com")
    await client.post(
        "/api/users",
        json={"email": "member@rbac3.com", "password": "supersecret123", "role": "member"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    member_token = await _login(client, "member@rbac3.com", "rbac-org3")

    create_resp = await client.post(
        "/api/projects", json={"name": "Owner's project"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    project_id = create_resp.json()["id"]

    del_resp = await client.delete(
        f"/api/projects/{project_id}", headers={"Authorization": f"Bearer {member_token}"}
    )
    assert del_resp.status_code == 403


async def test_member_can_still_create_and_read_projects(client):
    """Members have write access to business resources, just not admin actions."""
    owner_token = await _signup(client, "RBAC Org4", "owner@rbac4.com")
    await client.post(
        "/api/users",
        json={"email": "member@rbac4.com", "password": "supersecret123", "role": "member"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    member_token = await _login(client, "member@rbac4.com", "rbac-org4")

    resp = await client.post(
        "/api/projects", json={"name": "Member's project"},
        headers={"Authorization": f"Bearer {member_token}"},
    )
    assert resp.status_code == 201


async def test_only_owner_can_change_roles(client):
    owner_token = await _signup(client, "RBAC Org5", "owner@rbac5.com")
    invite_resp = await client.post(
        "/api/users",
        json={"email": "admin@rbac5.com", "password": "supersecret123", "role": "admin"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    admin_id = invite_resp.json()["id"]
    admin_token = await _login(client, "admin@rbac5.com", "rbac-org5")

    # Admin tries to change someone's role -> forbidden, only OWNER can
    resp = await client.patch(
        f"/api/users/{admin_id}/role", json={"role": "member"},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert resp.status_code == 403

    # Owner can change it
    resp2 = await client.patch(
        f"/api/users/{admin_id}/role", json={"role": "member"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert resp2.status_code == 200
    assert resp2.json()["role"] == "member"
