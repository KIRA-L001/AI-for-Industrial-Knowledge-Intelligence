"""Compliance module tests: state machine, rules engine, lifecycle, analytics, RBAC."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.models.enums import ViolationStatus, can_transition_violation


# --- pure state machine -----------------------------------------------
def test_violation_transition_rules() -> None:
    assert can_transition_violation(ViolationStatus.DETECTED, ViolationStatus.ASSIGNED)
    assert can_transition_violation(ViolationStatus.IN_PROGRESS, ViolationStatus.RESOLVED)
    assert can_transition_violation(ViolationStatus.RESOLVED, ViolationStatus.VERIFIED)
    assert can_transition_violation(ViolationStatus.VERIFIED, ViolationStatus.CLOSED)
    # Illegal jumps.
    assert not can_transition_violation(ViolationStatus.DETECTED, ViolationStatus.CLOSED)
    assert not can_transition_violation(ViolationStatus.CLOSED, ViolationStatus.IN_PROGRESS)
    assert not can_transition_violation(ViolationStatus.DISMISSED, ViolationStatus.ASSIGNED)


def _auth(client: TestClient) -> dict:
    token = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Acme Compliance",
            "email": "comp@acme.example.com",
            "full_name": "Compliance Tester",
            "password": "supersecret1",
        },
    ).json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _add_offline_pump(client: TestClient, auth: dict) -> dict:
    resp = client.post(
        "/api/v1/equipment",
        headers=auth,
        json={"tag": "P-101", "name": "Feed Pump", "status": "offline", "criticality": "high"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


# --- rules engine -------------------------------------------------------
def test_evaluate_seeds_rules_and_detects(client: TestClient) -> None:
    auth = _auth(client)
    _add_offline_pump(client, auth)

    result = client.post("/api/v1/compliance/evaluate", headers=auth)
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["rules_evaluated"] >= 1
    assert body["violations_detected"] >= 1  # offline pump flagged

    rules = client.get("/api/v1/compliance/rules", headers=auth).json()
    assert len(rules) >= 5  # default catalog seeded
    standards = {r["standard"] for r in rules}
    assert "OSHA 1910" in standards and "ISO 9001" in standards

    violations = client.get("/api/v1/compliance/violations", headers=auth).json()
    assert violations["total"] >= 1
    v = violations["items"][0]
    assert v["code"].startswith("VIO-")
    assert v["status"] == "detected"
    assert v["evidence"]  # evidence captured
    assert v["ai_summary"]  # AI summary written
    kinds = {e["kind"] for e in v["events"]}
    assert "detected" in kinds


def test_evaluate_is_idempotent(client: TestClient) -> None:
    auth = _auth(client)
    _add_offline_pump(client, auth)
    first = client.post("/api/v1/compliance/evaluate", headers=auth).json()
    second = client.post("/api/v1/compliance/evaluate", headers=auth).json()
    assert first["violations_detected"] >= 1
    assert second["violations_detected"] == 0  # no duplicates
    assert second["open_total"] == first["open_total"]


def test_custom_rule_no_code_change(client: TestClient) -> None:
    """A new standard is pure configuration."""
    auth = _auth(client)
    _add_offline_pump(client, auth)
    resp = client.post(
        "/api/v1/compliance/rules",
        headers=auth,
        json={
            "name": "Critical asset offline",
            "standard": "ISO 45001",
            "condition": "equipment_status",
            "params": {"statuses": ["offline"]},
            "severity": "critical",
        },
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["code"].startswith("RULE-")

    client.post("/api/v1/compliance/evaluate", headers=auth)
    violations = client.get("/api/v1/compliance/violations", headers=auth).json()
    assert any(v["standard"] == "ISO 45001" for v in violations["items"])


# --- violation lifecycle --------------------------------------------------
def _detect_one(client: TestClient, auth: dict) -> dict:
    _add_offline_pump(client, auth)
    client.post("/api/v1/compliance/evaluate", headers=auth)
    return client.get("/api/v1/compliance/violations", headers=auth).json()["items"][0]


def _transition(client: TestClient, auth: dict, vid: str, to: str, **extra):  # noqa: ANN202
    return client.post(
        f"/api/v1/compliance/violations/{vid}/transition",
        headers=auth, json={"to_status": to, **extra},
    )


def test_full_lifecycle(client: TestClient) -> None:
    auth = _auth(client)
    v = _detect_one(client, auth)
    me = client.get("/api/v1/auth/me", headers=auth).json()

    assigned = client.post(
        f"/api/v1/compliance/violations/{v['id']}/assign",
        headers=auth, json={"assigned_to": me["id"]},
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["status"] == "assigned"

    assert _transition(client, auth, v["id"], "in_progress").status_code == 200
    resolved = _transition(
        client, auth, v["id"], "resolved", resolution="Pump restored to service"
    )
    assert resolved.status_code == 200
    assert resolved.json()["resolution"] == "Pump restored to service"
    assert _transition(client, auth, v["id"], "verified").status_code == 200
    closed = _transition(client, auth, v["id"], "closed")
    assert closed.status_code == 200
    kinds = {e["kind"] for e in closed.json()["events"]}
    assert {"detected", "assignment", "status_change"} <= kinds


def test_invalid_transition_rejected(client: TestClient) -> None:
    auth = _auth(client)
    v = _detect_one(client, auth)
    resp = _transition(client, auth, v["id"], "closed")  # detected → closed illegal
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "conflict"


# --- analytics + score -----------------------------------------------------
def test_analytics_score_and_summary(client: TestClient) -> None:
    auth = _auth(client)
    a = client.get("/api/v1/compliance/analytics", headers=auth).json()
    assert a["score"] == 100  # clean slate
    assert a["open_count"] == 0
    assert a["ai_summary"]

    _detect_one(client, auth)
    a = client.get("/api/v1/compliance/analytics", headers=auth).json()
    assert a["score"] < 100  # open violations penalize the score
    assert a["open_count"] >= 1
    assert a["by_severity"] and a["by_status"] and a["by_standard"]
    assert a["trend"]
    assert a["high_risk_equipment"]  # offline pump is at risk


def test_resolving_restores_score(client: TestClient) -> None:
    auth = _auth(client)
    violations = _detect_one(client, auth)  # noqa: F841
    me = client.get("/api/v1/auth/me", headers=auth).json()
    before = client.get("/api/v1/compliance/analytics", headers=auth).json()["score"]

    items = client.get("/api/v1/compliance/violations", headers=auth).json()["items"]
    for v in items:
        client.post(
            f"/api/v1/compliance/violations/{v['id']}/assign",
            headers=auth, json={"assigned_to": me["id"]},
        )
        _transition(client, auth, v["id"], "in_progress")
        _transition(client, auth, v["id"], "resolved", resolution="fixed")
        _transition(client, auth, v["id"], "verified")
        _transition(client, auth, v["id"], "closed")

    after = client.get("/api/v1/compliance/analytics", headers=auth).json()["score"]
    assert after == 100 > before


# --- auth / RBAC -----------------------------------------------------------
def test_unauthenticated_denied(client: TestClient) -> None:
    assert client.get("/api/v1/compliance/violations").status_code == 401
    assert client.get("/api/v1/compliance/analytics").status_code == 401
    assert client.post("/api/v1/compliance/evaluate").status_code == 401


def test_violation_auto_resolves_when_condition_clears(client: TestClient) -> None:
    """Fixing the equipment + re-evaluating closes the violation automatically."""
    auth = _auth(client)
    eq = client.post(
        "/api/v1/equipment", headers=auth,
        json={"tag": "AR-1", "name": "Auto Resolve Pump", "status": "offline"},
    ).json()
    client.post("/api/v1/compliance/evaluate", headers=auth)
    open_v = [
        v for v in client.get(
            "/api/v1/compliance/violations?limit=200", headers=auth
        ).json()["items"]
        if v["subject_ref"] == f"equipment:{eq['id']}" and v["status"] == "detected"
    ]
    assert open_v, "offline equipment should create a violation"

    # Repair the equipment; next evaluation closes the violation automatically.
    client.patch(f"/api/v1/equipment/{eq['id']}", headers=auth, json={"status": "operational"})
    result = client.post("/api/v1/compliance/evaluate", headers=auth).json()
    assert result["auto_resolved"] >= 1
    after = client.get(f"/api/v1/compliance/violations/{open_v[0]['id']}", headers=auth).json()
    assert after["status"] == "closed"
