"""Analytics overview tests."""

from fastapi.testclient import TestClient


def _token(client: TestClient) -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Acme",
            "email": "ana@acme.example.com",
            "full_name": "Ana Tester",
            "password": "supersecret1",
        },
    )
    return resp.json()["tokens"]["access_token"]


def test_overview_reflects_created_entities(client: TestClient) -> None:
    token = _token(client)
    auth = {"Authorization": f"Bearer {token}"}

    client.post(
        "/api/v1/equipment",
        headers=auth,
        json={"tag": "P-101", "name": "Pump", "criticality": "high"},
    )
    client.post("/api/v1/projects", headers=auth, json={"name": "TA-2026"})

    resp = client.get("/api/v1/analytics/overview", headers=auth)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["kpis"]["equipment"] == 1
    assert body["kpis"]["projects"] == 1
    assert body["equipment_criticality"].get("high") == 1


def test_overview_requires_auth(client: TestClient) -> None:
    assert client.get("/api/v1/analytics/overview").status_code == 401


# --- full dashboard ------------------------------------------------------
def test_dashboard_composes_all_sections(client: TestClient) -> None:
    token = _token(client)
    auth = {"Authorization": f"Bearer {token}"}

    client.post(
        "/api/v1/equipment",
        headers=auth,
        json={"tag": "P-102", "name": "Pump", "status": "offline", "criticality": "critical"},
    )
    client.post("/api/v1/compliance/evaluate", headers=auth)

    resp = client.get("/api/v1/analytics/dashboard", headers=auth)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    for section in ("executive", "equipment", "maintenance", "compliance", "ai", "graph"):
        assert section in body, section

    ex = body["executive"]
    assert ex["compliance_score"] < 100  # offline pump violated a rule
    assert ex["active_alerts"] >= 1
    assert body["equipment"]["availability"] == 0.0  # 1 asset, offline
    assert body["graph"]["nodes"] == 0 and body["graph"]["density"] == 0.0

    # Insights fire for the offline asset + critical violation.
    severities = {i["severity"] for i in body["insights"]}
    assert "critical" in severities or "warning" in severities


def test_export_csv(client: TestClient) -> None:
    token = _token(client)
    auth = {"Authorization": f"Bearer {token}"}
    resp = client.get("/api/v1/analytics/export", headers=auth)
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    lines = resp.text.strip().splitlines()
    assert lines[0] == "section,metric,value"
    assert any(line.startswith("executive,") for line in lines)


def test_dashboard_requires_auth(client: TestClient) -> None:
    assert client.get("/api/v1/analytics/dashboard").status_code == 401
    assert client.get("/api/v1/analytics/export").status_code == 401
