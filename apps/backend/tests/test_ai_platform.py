"""KIRA AI platform tests: tools, permissions, intent planner, orchestrator, eval."""

from __future__ import annotations

import asyncio
import uuid

from fastapi.testclient import TestClient

from app.ai.evaluators import citation_accuracy, evaluate, grounding
from app.ai.planner import Planner
from app.ai.tools import Tool, ToolContext, ToolRegistry, ToolResult
from app.services.retrieval import Citation


# --- tool registry + permission enforcement ---------------------------
def _ctx(perms: set[str]) -> ToolContext:
    return ToolContext(organization_id=uuid.uuid4(), permissions=frozenset(perms), services=None)  # type: ignore[arg-type]


def test_registry_denies_without_permission() -> None:
    reg = ToolRegistry()
    called = {"n": 0}

    async def _fn(ctx: ToolContext, **_: object) -> ToolResult:
        called["n"] += 1
        return ToolResult(tool="secret", text="data")

    reg.register(Tool("secret", "d", "documents.view", _fn))

    denied = asyncio.run(reg.run("secret", _ctx(set())))
    assert not denied.ok and "denied" in denied.text.lower()
    assert called["n"] == 0  # tool body never ran

    ok = asyncio.run(reg.run("secret", _ctx({"documents.view"})))
    assert ok.ok and ok.text == "data" and called["n"] == 1


def test_registry_allowed_helper() -> None:
    reg = ToolRegistry()
    reg.register(Tool("t", "d", "equipment.view", lambda *a, **k: None))  # type: ignore[arg-type]
    assert reg.allowed("t", frozenset({"equipment.view"}))
    assert not reg.allowed("t", frozenset())
    assert not reg.allowed("missing", frozenset({"equipment.view"}))


# --- intent planner ----------------------------------------------------
def test_greeting_uses_no_tools() -> None:
    d = Planner().plan("hi")
    assert d.intent == "greeting"
    assert d.tools == []
    assert not d.requires_web


def test_general_knowledge_no_rag_by_default() -> None:
    d = Planner().plan("What is pump cavitation?")
    assert d.intent == "general_knowledge"
    assert d.tools == []


def test_company_question_selects_internal_tools() -> None:
    d = Planner().plan("Show the maintenance history for Pump P-101")
    assert d.intent in ("maintenance", "equipment", "company_knowledge")
    names = d.tool_names()
    assert "maintenance_lookup" in names or "equipment_lookup" in names
    assert "document_search" in names


def test_web_search_only_for_latest_intent() -> None:
    d = Planner().plan("What is the latest OSHA confined space regulation?")
    assert d.requires_web
    assert "web_search" in d.tool_names()


def test_compliance_compares_internal_and_web() -> None:
    d = Planner().plan("Compare our SOP with API 570 latest revision")
    assert d.intent == "compliance"
    names = d.tool_names()
    assert "document_search" in names
    assert "web_search" in names


def test_analysis_selects_analytics() -> None:
    d = Planner().plan("Show downtime trends and maintenance KPIs")
    assert d.intent == "analytics"
    assert "analytics_query" in d.tool_names()


# --- evaluation metrics ------------------------------------------------
def test_citation_accuracy() -> None:
    cites = [Citation("c1", "d1", 1, "t", 1.0)]
    assert citation_accuracy("Answer with support [1].", cites) == 1.0
    assert citation_accuracy("Bogus marker [3].", cites) == 0.0  # index out of range
    assert citation_accuracy("No markers here.", []) == 1.0


def test_grounding_detects_ungrounded_answer() -> None:
    ctx = "pump seal failed due to dry running during startup"
    assert grounding("pump seal failed during startup", ctx) > 0.5
    assert grounding("the weather is sunny today", ctx) < 0.2


def test_evaluate_bundle() -> None:
    cites = [Citation("c1", "d1", 1, "pump seal failure", 2.0)]
    m = evaluate(
        answer="Pump seal failure [1].", context="pump seal failure detail",
        citations=cites, tool_success_rate=1.0, latency_ms=12.5,
    )
    assert m.citation_count == 1 and m.citation_accuracy == 1.0 and m.latency_ms == 12.5


# --- end-to-end KIRA endpoint (permission-aware) ----------------------
def _register(client: TestClient) -> dict:
    return client.post(
        "/api/v1/auth/register",
        json={
            "organization_name": "Acme AI",
            "email": "ai@acme.example.com",
            "full_name": "AI Tester",
            "password": "supersecret1",
        },
    ).json()


def _ingest(client: TestClient, auth: dict) -> None:
    content = b"Pump P-101 seal failed due to dry running during startup per OISD-STD-105."
    up = client.post(
        "/api/v1/documents/upload", headers=auth,
        files={"file": ("rca.csv", content, "text/csv")},
    )
    doc_id = up.json()["id"]
    for step in ("process", "analyze", "embed"):
        client.post(f"/api/v1/documents/{doc_id}/{step}", headers=auth)


def test_kira_chat_returns_answer(client: TestClient) -> None:
    token = _register(client)["tokens"]["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    _ingest(client, auth)

    resp = client.post(
        "/api/v1/chat/kira",
        headers=auth,
        json={"message": "What happened to the pump seal failure?"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["answer"]
    assert body["intent"] in ("maintenance", "equipment", "company_knowledge")
    assert body["resources"]  # resource chips surfaced
    assert 0.0 <= body["confidence"] <= 1.0


def test_kira_greeting_uses_no_documents(client: TestClient) -> None:
    token = _register(client)["tokens"]["access_token"]
    auth = {"Authorization": f"Bearer {token}"}

    resp = client.post(
        "/api/v1/chat/kira",
        headers=auth,
        json={"message": "hi"},
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["intent"] == "greeting"
    assert body["citations"] == []
    assert body["answer"]  # conversational, no RAG


def test_agents_endpoint_empty(client: TestClient) -> None:
    token = _register(client)["tokens"]["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    resp = client.get("/api/v1/agents", headers=auth)
    assert resp.status_code == 200
    assert resp.json() == []  # agents are internal tools now


def test_kira_stream_emits_steps_and_meta(client: TestClient) -> None:
    token = _register(client)["tokens"]["access_token"]
    auth = {"Authorization": f"Bearer {token}"}
    _ingest(client, auth)

    resp = client.post(
        "/api/v1/chat/kira/stream",
        headers=auth,
        json={"message": "What happened to the pump seal failure?"},
    )
    assert resp.status_code == 200, resp.text
    events = [line for line in resp.text.splitlines() if line.startswith("data:")]
    types = [e.split("data: ", 1)[1] for e in events if e != "data: [DONE]"]

    parsed = [__import__("json").loads(t) for t in types]
    assert any(p.get("step") for p in parsed)        # progressive thinking steps
    assert any("token" in p for p in parsed)          # streamed answer tokens
    meta = [p for p in parsed if "resources" in p or "confidence" in p]
    assert meta, "final meta event with resources/confidence must be present"
    assert 0.0 <= meta[0]["confidence"] <= 1.0
