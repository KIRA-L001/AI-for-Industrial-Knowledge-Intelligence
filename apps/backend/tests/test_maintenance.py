"""Maintenance module tests: state machine, lifecycle, analytics, RBAC/auth."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.models.enums import WorkOrderStatus, can_transition


# --- pure state machine -----------------------------------------------
def test_transition_rules() -> None:
    assert can_transition(WorkOrderStatus.DRAFT, WorkOrderStatus.PENDING_APPROVAL)
    assert can_transition(WorkOrderStatus.IN_PROGRESS, WorkOrderStatus.COMPLETED)
    assert can_transition(WorkOrderStatus.COMPLETED, WorkOrderStatus.CLOSED)
    # Illegal jumps.
    assert not can_transition(WorkOrderStatus.DRAFT, WorkOrderStatus.COMPLETED)
    assert not can_transition(WorkOrderStatus.CLOSED, WorkOrderStatus.IN_PROGRESS)
    assert not can_transition(WorkOrderStatus.CANCELLED, WorkOrderStatus.DRAFT)


def _auth(client: TestClient) -> dict:
    token = client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Acme Maint",
            "email": "wo@acme.example.com",
            "full_name": "WO Tester",
            "password": "supersecret1",
        },
    ).json()["tokens"]["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create(client: TestClient, auth: dict, **over) -> dict:
    body = {"title": "Replace pump seal", "maintenance_type": "corrective", "priority": "high"}
    body.update(over)
    resp = client.post("/api/v1/maintenance/work-orders", headers=auth, json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()


# --- lifecycle ---------------------------------------------------------
def test_create_assigns_sequential_code(client: TestClient) -> None:
    auth = _auth(client)
    first = _create(client, auth)
    second = _create(client, auth)
    assert first["code"] == "WO-0001"
    assert second["code"] == "WO-0002"
    assert first["status"] == "draft"


def _transition(client: TestClient, auth: dict, wo_id: str, to: str, **extra):  # noqa: ANN202
    return client.post(
        f"/api/v1/maintenance/work-orders/{wo_id}/transition",
        headers=auth, json={"to_status": to, **extra},
    )


def test_full_lifecycle_with_completion_hooks(client: TestClient) -> None:
    auth = _auth(client)
    wo = _create(client, auth)
    wid = wo["id"]

    for to in ("pending_approval", "approved", "assigned", "in_progress"):
        assert _transition(client, auth, wid, to).status_code == 200

    done = _transition(client, auth, wid, "completed", actual_minutes=90, final_cost=250.0)
    assert done.status_code == 200
    body = done.json()
    assert body["status"] == "completed"
    assert body["actual_minutes"] == 90
    assert body["ai_summary"]  # AI summary hook fired
    kinds = {e["kind"] for e in body["events"]}
    assert {"created", "status_change", "ai_summary"} <= kinds


def test_invalid_transition_rejected(client: TestClient) -> None:
    auth = _auth(client)
    wo = _create(client, auth)
    # draft → completed is illegal.
    resp = _transition(client, auth, wo["id"], "completed")
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "conflict"


def test_approve_endpoint(client: TestClient) -> None:
    auth = _auth(client)
    wo = _create(client, auth)
    _transition(client, auth, wo["id"], "pending_approval")
    approved = client.post(f"/api/v1/maintenance/work-orders/{wo['id']}/approve", headers=auth)
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"


# --- analytics + filters ----------------------------------------------
def test_analytics_reflects_work_orders(client: TestClient) -> None:
    auth = _auth(client)
    _create(client, auth)
    wo = _create(client, auth)
    for to in ("pending_approval", "approved", "assigned", "in_progress"):
        _transition(client, auth, wo["id"], to)
    _transition(client, auth, wo["id"], "completed", actual_minutes=60, final_cost=100.0)

    a = client.get("/api/v1/maintenance/analytics", headers=auth).json()
    assert a["total"] == 2
    assert a["by_status"]["draft"] == 1
    assert a["by_status"]["completed"] == 1
    assert a["mttr_minutes"] == 60.0
    assert a["total_cost"] == 100.0
    assert 0.0 <= a["completion_rate"] <= 1.0


def test_status_filter(client: TestClient) -> None:
    auth = _auth(client)
    _create(client, auth)  # draft
    wo = _create(client, auth)
    _transition(client, auth, wo["id"], "pending_approval")
    resp = client.get("/api/v1/maintenance/work-orders?status=draft", headers=auth)
    assert resp.status_code == 200
    assert resp.json()["total"] == 1


# --- auth --------------------------------------------------------------
def test_unauthenticated_denied(client: TestClient) -> None:
    assert client.get("/api/v1/maintenance/work-orders").status_code == 401
    assert client.get("/api/v1/maintenance/analytics").status_code == 401
