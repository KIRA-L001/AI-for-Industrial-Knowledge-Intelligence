"""Settings module tests: sectioned get/update/reset, RBAC gating, system info."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _auth(client: TestClient, email: str = "set@acme.example.com") -> dict:
    token = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Acme Settings",
            "email": email,
            "full_name": "Settings Tester",
            "password": "supersecret1",
        },
    ).json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_get_settings_merges_defaults(client: TestClient) -> None:
    auth = _auth(client)
    resp = client.get("/api/v1/settings", headers=auth)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["organization_name"] == "Acme Settings"
    for section in ("organization", "ai", "knowledge", "security",
                    "notifications", "integrations", "appearance"):
        assert section in body["sections"], section
    assert body["sections"]["ai"]["rag_top_k"] == 6  # default
    assert body["edit_permissions"]["ai"] == "ai.configure"


def test_update_and_reset_section(client: TestClient) -> None:
    auth = _auth(client)
    up = client.put("/api/v1/settings/ai", headers=auth, json={"rag_top_k": 10})
    assert up.status_code == 200, up.text
    assert up.json()["rag_top_k"] == 10
    assert up.json()["temperature"] == 0.2  # untouched default survives

    # Persisted.
    got = client.get("/api/v1/settings", headers=auth).json()
    assert got["sections"]["ai"]["rag_top_k"] == 10

    # Reset restores defaults.
    reset = client.delete("/api/v1/settings/ai", headers=auth)
    assert reset.status_code == 200
    assert reset.json()["rag_top_k"] == 6


def test_unknown_section_and_keys_rejected(client: TestClient) -> None:
    auth = _auth(client)
    assert client.put("/api/v1/settings/nope", headers=auth, json={}).status_code == 400
    bad = client.put("/api/v1/settings/ai", headers=auth, json={"hax": 1})
    assert bad.status_code == 400
    assert "hax" in bad.json()["error"]["message"]


def test_system_info(client: TestClient) -> None:
    auth = _auth(client)
    client.post(
        "/api/v1/equipment", headers=auth, json={"tag": "P-1", "name": "Pump"}
    )
    resp = client.get("/api/v1/settings/system", headers=auth)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["database"] == "healthy"
    assert body["counts"]["equipment"] == 1
    assert body["version"]


def test_user_management(client: TestClient) -> None:
    auth = _auth(client)
    users = client.get("/api/v1/admin/users", headers=auth)
    assert users.status_code == 200, users.text
    assert len(users.json()) == 1
    me = users.json()[0]

    # Cannot deactivate self.
    conflict = client.post(
        f"/api/v1/admin/users/{me['id']}/activate", headers=auth, json={"is_active": False}
    )
    assert conflict.status_code == 409


def test_settings_require_auth(client: TestClient) -> None:
    assert client.get("/api/v1/settings").status_code == 401
    assert client.get("/api/v1/settings/system").status_code == 401
    assert client.get("/api/v1/admin/users").status_code == 401
