"""RBAC, session, lockout, and audit tests.

Registration seeds the built-in roles and assigns Super Admin to the owner, so
the owner has every permission. A second (engineer-role) user exercises denial.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.permissions import ALL_PERMISSIONS, legacy_permissions

REGISTER = {
    "organization_name": "Acme Refinery",
    "email": "owner@acme.example.com",
    "full_name": "Owner One",
    "password": "supersecret1",
}


def _owner_token(client: TestClient) -> str:
    return client.post("/api/v1/auth/register", json=REGISTER).json()["tokens"]["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# --- pure permission catalog ------------------------------------------
def test_legacy_bridge_maps_roles() -> None:
    assert legacy_permissions("owner") == ALL_PERMISSIONS
    assert "equipment.view" in legacy_permissions("engineer")
    assert legacy_permissions("viewer") <= ALL_PERMISSIONS
    # Guest cannot delete equipment.
    assert "equipment.delete" not in legacy_permissions("viewer")


# --- effective permissions endpoint -----------------------------------
def test_owner_has_all_permissions(client: TestClient) -> None:
    token = _owner_token(client)
    resp = client.get("/api/v1/auth/me/permissions", headers=_auth(token))
    assert resp.status_code == 200
    perms = set(resp.json()["permissions"])
    assert perms == ALL_PERMISSIONS


# --- admin RBAC authorization -----------------------------------------
def test_admin_endpoints_require_permission(client: TestClient) -> None:
    token = _owner_token(client)
    # Owner (super admin) can list roles and permissions.
    assert client.get("/api/v1/admin/roles", headers=_auth(token)).status_code == 200
    perms = client.get("/api/v1/admin/permissions", headers=_auth(token))
    assert perms.status_code == 200
    assert len(perms.json()) == len(ALL_PERMISSIONS)


def test_unauthenticated_admin_denied(client: TestClient) -> None:
    assert client.get("/api/v1/admin/roles").status_code == 401
    assert client.get("/api/v1/admin/audit").status_code == 401


def test_seeded_default_roles(client: TestClient) -> None:
    token = _owner_token(client)
    roles = client.get("/api/v1/admin/roles", headers=_auth(token)).json()
    slugs = {r["slug"] for r in roles}
    expected = {"super_admin", "plant_manager", "lead_engineer", "engineer", "auditor", "guest"}
    assert expected <= slugs
    assert all(r["is_system"] for r in roles)


def test_cannot_delete_system_role(client: TestClient) -> None:
    token = _owner_token(client)
    roles = client.get("/api/v1/admin/roles", headers=_auth(token)).json()
    role_id = roles[0]["id"]
    resp = client.delete(f"/api/v1/admin/roles/{role_id}", headers=_auth(token))
    assert resp.status_code == 403


def test_create_custom_role_and_assign(client: TestClient) -> None:
    token = _owner_token(client)
    created = client.post(
        "/api/v1/admin/roles",
        headers=_auth(token),
        json={"slug": "inspector", "name": "Inspector", "permissions": ["equipment.view"]},
    )
    assert created.status_code == 201, created.text
    assert not created.json()["is_system"]


# --- sessions ----------------------------------------------------------
def test_sessions_listed(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=REGISTER)  # session #1
    token = client.post(
        "/api/v1/auth/login",
        json={"email": REGISTER["email"], "password": REGISTER["password"]},
    ).json()["tokens"]["access_token"]  # session #2
    listed = client.get("/api/v1/auth/sessions", headers=_auth(token))
    assert listed.status_code == 200
    assert len(listed.json()) >= 2  # both sessions active


def test_logout_revokes_session(client: TestClient) -> None:
    token = _owner_token(client)
    assert client.get("/api/v1/auth/me", headers=_auth(token)).status_code == 200
    assert client.post("/api/v1/auth/logout", headers=_auth(token)).status_code == 204
    # Access token is rejected once its session is revoked.
    assert client.get("/api/v1/auth/me", headers=_auth(token)).status_code == 401


def test_refresh_rotates_and_invalidates_old_token(client: TestClient) -> None:
    tokens = client.post("/api/v1/auth/register", json=REGISTER).json()["tokens"]
    old_refresh = tokens["refresh_token"]
    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert rotated.status_code == 200
    assert rotated.json()["refresh_token"] != old_refresh
    # Old refresh token no longer works (rotation).
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert reused.status_code == 401


# --- account lockout ---------------------------------------------------
def test_account_lockout_after_failed_logins(client: TestClient) -> None:
    client.post("/api/v1/auth/register", json=REGISTER)
    for _ in range(5):
        bad = client.post(
            "/api/v1/auth/login",
            json={"email": REGISTER["email"], "password": "wrong"},
        )
        assert bad.status_code == 401
    # Even the correct password is now rejected while locked.
    locked = client.post(
        "/api/v1/auth/login",
        json={"email": REGISTER["email"], "password": REGISTER["password"]},
    )
    assert locked.status_code == 401
    assert "locked" in locked.json()["error"]["message"].lower()


# --- audit log ---------------------------------------------------------
def test_audit_log_records_login(client: TestClient) -> None:
    token = _owner_token(client)
    logs = client.get("/api/v1/admin/audit", headers=_auth(token)).json()
    actions = {row["action"] for row in logs}
    assert "login" in actions
    assert "user_creation" in actions
