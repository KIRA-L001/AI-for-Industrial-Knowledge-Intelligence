"""Engineer join-request approval flow + ownership-scoped delete rules."""

from fastapi.testclient import TestClient


def _register(client: TestClient, org: str, email: str, role: str) -> dict:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": org,
            "email": email,
            "full_name": email.split("@")[0],
            "password": "supersecret1",
            "role": role,
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, email: str):  # noqa: ANN202
    return client.post(
        "/api/v1/auth/login", json={"email": email, "password": "supersecret1"}
    )


def test_engineer_join_approval_and_delete_rules(client: TestClient) -> None:
    # Lead creates the org and uploads a doc + equipment.
    lead = _register(client, "Plant One", "lead@p1.example.com", "lead")
    lead_auth = _auth(lead["tokens"]["access_token"])
    doc = client.post(
        "/api/v1/documents/upload",
        headers=lead_auth,
        files={"file": ("sop.csv", b"a,b\n1,2", "text/csv")},
    ).json()
    assert doc["visibility"] == "public"
    eq = client.post(
        "/api/v1/equipment", headers=lead_auth, json={"tag": "P-101", "name": "Pump"}
    ).json()

    # Engineer registers against the SAME org name -> pending, no session.
    joined = _register(client, "Plant One", "eng@p1.example.com", "engineer")
    assert joined["pending"] is True
    assert joined["tokens"] is None
    assert joined["user"]["organization_id"] == lead["user"]["organization_id"]

    # Cannot log in while pending.
    denied = _login(client, "eng@p1.example.com")
    assert denied.status_code == 401
    assert "approval" in denied.json()["error"]["message"].lower()

    # Lead sees the pending engineer and approves.
    users = client.get("/api/v1/admin/users", headers=lead_auth).json()
    eng_row = next(u for u in users if u["email"] == "eng@p1.example.com")
    assert eng_row["is_active"] is False and eng_row["is_verified"] is False
    ok = client.post(
        f"/api/v1/admin/users/{eng_row['id']}/activate",
        headers=lead_auth,
        json={"is_active": True},
    )
    assert ok.status_code == 200

    # Approved engineer logs in and sees the lead's org data.
    eng_auth = _auth(_login(client, "eng@p1.example.com").json()["tokens"]["access_token"])
    assert client.get("/api/v1/documents", headers=eng_auth).json()["total"] == 1
    assert client.get("/api/v1/equipment", headers=eng_auth).json()["total"] == 1

    # Engineer cannot delete the lead's document or any equipment...
    assert client.delete(f"/api/v1/documents/{doc['id']}", headers=eng_auth).status_code == 403
    assert client.delete(f"/api/v1/equipment/{eq['id']}", headers=eng_auth).status_code == 403

    # ...but can delete their own upload; the lead can delete anything.
    own = client.post(
        "/api/v1/documents/upload",
        headers=eng_auth,
        files={"file": ("mine.csv", b"x,y\n3,4", "text/csv")},
    ).json()
    assert own["visibility"] == "private"
    assert client.delete(f"/api/v1/documents/{own['id']}", headers=eng_auth).status_code == 204
    assert client.delete(f"/api/v1/documents/{doc['id']}", headers=lead_auth).status_code == 204
    assert client.delete(f"/api/v1/equipment/{eq['id']}", headers=lead_auth).status_code == 204


def test_reject_pending_engineer(client: TestClient) -> None:
    lead = _register(client, "Plant Two", "lead@p2.example.com", "lead")
    lead_auth = _auth(lead["tokens"]["access_token"])
    joined = _register(client, "Plant Two", "eng@p2.example.com", "engineer")

    resp = client.delete(f"/api/v1/admin/users/{joined['user']['id']}", headers=lead_auth)
    assert resp.status_code == 204
    # Rejected account is gone entirely.
    assert _login(client, "eng@p2.example.com").status_code == 401
