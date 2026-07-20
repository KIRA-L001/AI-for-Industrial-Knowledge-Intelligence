"""Analytics service: organization-scoped aggregates for the dashboard.

`overview()` is the original lightweight endpoint (unchanged, backward
compatible). `dashboard()` composes the per-module analytics that already
exist (maintenance, compliance, AI metrics, knowledge graph) into one
payload plus deterministic AI insights — no duplicate aggregation logic.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.document import Document
from app.models.equipment import Equipment
from app.models.knowledge import Entity, Relationship
from app.models.project import Project


class AnalyticsService:
    """Read-only aggregate queries scoped to an organization."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def _count(self, model: type, organization_id: uuid.UUID) -> int:
        result = await self.session.execute(
            select(func.count()).select_from(model).where(
                model.organization_id == organization_id  # type: ignore[attr-defined]
            )
        )
        return result.scalar_one()

    async def _distribution(
        self, model: type, field: str, organization_id: uuid.UUID
    ) -> dict[str, int]:
        column = getattr(model, field)
        result = await self.session.execute(
            select(column, func.count())
            .where(model.organization_id == organization_id)  # type: ignore[attr-defined]
            .group_by(column)
        )
        return {str(key): int(count) for key, count in result.all()}

    async def overview(self, organization_id: uuid.UUID) -> dict[str, object]:
        return {
            "kpis": {
                "documents": await self._count(Document, organization_id),
                "equipment": await self._count(Equipment, organization_id),
                "projects": await self._count(Project, organization_id),
                "entities": await self._count(Entity, organization_id),
            },
            "document_status": await self._distribution(
                Document, "status", organization_id
            ),
            "equipment_status": await self._distribution(
                Equipment, "status", organization_id
            ),
            "equipment_criticality": await self._distribution(
                Equipment, "criticality", organization_id
            ),
        }

    # --- full dashboard ---------------------------------------------------
    async def dashboard(self, organization_id: uuid.UUID) -> dict[str, object]:
        """Executive + per-module analytics + AI insights in one payload."""
        from app.ai.evaluators import recent_metrics
        from app.repositories.catalog import (
            ComplianceRuleRepository,
            EquipmentRepository,
            ViolationRepository,
            WorkOrderRepository,
        )
        from app.repositories.document import DocumentRepository
        from app.services.compliance import ComplianceService
        from app.services.maintenance import MaintenanceService

        maint = await MaintenanceService(WorkOrderRepository(self.session)).analytics(
            organization_id
        )
        comp = await ComplianceService(
            ComplianceRuleRepository(self.session),
            ViolationRepository(self.session),
            EquipmentRepository(self.session),
            WorkOrderRepository(self.session),
            DocumentRepository(self.session),
        ).analytics(organization_id)

        # --- equipment ---
        eq_status = await self._distribution(Equipment, "status", organization_id)
        eq_crit = await self._distribution(Equipment, "criticality", organization_id)
        eq_total = sum(eq_status.values())
        operational = eq_status.get("operational", 0)
        availability = round(operational / eq_total, 3) if eq_total else None
        equipment = {
            "total": eq_total,
            "by_status": eq_status,
            "by_criticality": eq_crit,
            "availability": availability,
            "high_risk": comp["high_risk_equipment"],
        }

        # --- AI (from the evaluator ring buffer) ---
        rows = recent_metrics(limit=1000)
        def _avg(key: str) -> float | None:
            vals = [r[key] for r in rows if r.get(key) is not None]
            return round(sum(vals) / len(vals), 3) if vals else None
        agent_usage: dict[str, int] = {}
        for r in rows:
            agent_usage[r["agent"]] = agent_usage.get(r["agent"], 0) + 1
        ai = {
            "total_queries": len(rows),
            "agent_usage": agent_usage,
            "citation_accuracy": _avg("citation_accuracy"),
            "grounding": _avg("grounding"),  # hallucination proxy (higher = grounded)
            "context_relevance": _avg("context_relevance"),
            "tool_success_rate": _avg("tool_success_rate"),
            "avg_latency_ms": _avg("latency_ms"),
        }

        # --- knowledge graph ---
        nodes = await self._count(Entity, organization_id)
        edges = await self._count(Relationship, organization_id)
        doc_extracted = await self.session.execute(
            select(func.count()).select_from(Document).where(
                Document.organization_id == organization_id,
                Document.status == "extracted"
            )
        )
        doc_total = await self._count(Document, organization_id)
        extracted_count = doc_extracted.scalar_one()
        # Docs Ready = 100% when all docs extracted AND graph has nodes (synced at least once)
        docs_ready = (extracted_count == doc_total and nodes > 0) if doc_total else False
        graph = {
            "nodes": nodes,
            "edges": edges,
            "density": round(edges / (nodes * (nodes - 1)), 4) if nodes > 1 else 0.0,
            "by_entity_type": await self._distribution(
                Entity, "entity_type", organization_id
            ),
            "docs_ready": docs_ready,
        }

        # --- executive scores ---
        # Plant Health = (availability + compliance_score + completion_rate) / 3
        parts = [
            availability,
            comp["score"] / 100 if comp["score"] else 0,
            maint["completion_rate"] if maint["total"] else None,
        ]
        health_parts = [p for p in parts if p is not None]
        plant_health = round(sum(health_parts) / len(health_parts) * 100) if health_parts else None
        ai_health = None
        if rows:
            ai_parts = [v for v in (ai["citation_accuracy"], ai["grounding"],
                                    ai["tool_success_rate"]) if v is not None]
            ai_health = round(sum(ai_parts) / len(ai_parts) * 100) if ai_parts else None

        executive = {
            "plant_health": plant_health,
            "equipment_availability": availability,
            "maintenance_cost": maint["total_cost"],
            "open_work_orders": maint["open_count"],
            "overdue_work_orders": maint["overdue_count"],
            "compliance_score": comp["score"],
            "ai_health": ai_health,
            "active_alerts": maint["overdue_count"] + comp["open_count"],
        }

        return {
            "generated_at": datetime.now(UTC).isoformat(),
            "executive": executive,
            "equipment": equipment,
            "maintenance": maint,
            "compliance": comp,
            "ai": ai,
            "graph": graph,
            "insights": _insights(executive, equipment, maint, comp, graph),
        }


def _insights(
    executive: dict, equipment: dict, maint: dict, comp: dict, graph: dict
) -> list[dict[str, str]]:
    """Deterministic rule-based insights (severity: info/warning/critical)."""
    out: list[dict[str, str]] = []

    def add(severity: str, category: str, text: str) -> None:
        out.append({"severity": severity, "category": category, "text": text})

    crit_open = comp["by_severity"].get("critical", 0)
    if crit_open:
        add("critical", "compliance",
            f"{crit_open} critical compliance violation(s) open — resolve before next audit.")
    if equipment["high_risk"]:
        top = equipment["high_risk"][0]
        add("warning", "equipment",
            f"Equipment {top['equipment_id'][:8]}… has {top['open_violations']} open "
            "violation(s) — highest compliance risk in the plant.")
    offline = equipment["by_status"].get("offline", 0)
    if offline:
        add("warning", "equipment", f"{offline} asset(s) offline — availability is degraded.")
    if maint["overdue_count"]:
        add("warning", "maintenance",
            f"{maint['overdue_count']} work order(s) past due — growing backlog risk.")
    corrective = maint["by_type"].get("corrective", 0) + maint["by_type"].get("emergency", 0)
    preventive = maint["by_type"].get("preventive", 0) + maint["by_type"].get("predictive", 0)
    if corrective > preventive and (corrective + preventive) >= 5:
        add("warning", "maintenance",
            "Corrective work outweighs preventive — shift budget toward preventive "
            "maintenance to cut unplanned downtime and cost.")
    if maint["mttr_minutes"] and maint["mttr_minutes"] > 480:
        add("info", "maintenance",
            f"MTTR is {maint['mttr_minutes']} min — investigate repair bottlenecks.")
    if graph["nodes"] and graph["edges"] < graph["nodes"]:
        add("info", "knowledge",
            "Knowledge graph is sparse (fewer relationships than entities) — process more "
            "documents to improve coverage.")
    if executive["compliance_score"] == 100 and not maint["overdue_count"]:
        add("info", "plant", "No active alerts — plant is operating within all thresholds.")
    return out
