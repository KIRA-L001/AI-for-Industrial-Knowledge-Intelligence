"""Compliance service: configurable rules engine, violation lifecycle, analytics.

The engine evaluates DB-stored `ComplianceRule`s — new rules/standards (OSHA,
ISO 9001/14001/45001/55000, IEC, plant policies, ...) are pure configuration;
only a new *condition type* needs code (one evaluator in `_EVALUATORS`).
Detection is idempotent per (rule, subject): re-running never duplicates an
open violation. Lifecycle + event history mirror the maintenance module.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from app.core.errors import ConflictError, NotFoundError
from app.models.compliance import ComplianceRule, Violation, ViolationEvent
from app.models.enums import (
    OPEN_VIOLATION_STATUSES,
    SEVERITY_WEIGHT,
    RuleCondition,
    ViolationSeverity,
    ViolationStatus,
    can_transition_violation,
)
from app.repositories.catalog import (
    ComplianceRuleRepository,
    EquipmentRepository,
    ViolationRepository,
    WorkOrderRepository,
)
from app.repositories.document import DocumentRepository

# Seeded on first evaluation if the org has no rules yet. Pure data — edit or
# add rows via the API, no code change needed for new standards.
DEFAULT_RULES: list[dict[str, Any]] = [
    {
        "name": "Equipment out of service",
        "standard": "OSHA 1910",
        "condition": RuleCondition.EQUIPMENT_STATUS,
        "params": {"statuses": ["offline"]},
        "severity": ViolationSeverity.MAJOR,
    },
    {
        "name": "Degraded asset operating",
        "standard": "ISO 55000",
        "condition": RuleCondition.EQUIPMENT_STATUS,
        "params": {"statuses": ["degraded"]},
        "severity": ViolationSeverity.WARNING,
    },
    {
        "name": "Overdue inspection",
        "standard": "OSHA 1910",
        "condition": RuleCondition.WORK_ORDER_OVERDUE,
        "params": {"maintenance_types": ["inspection", "calibration"]},
        "severity": ViolationSeverity.MAJOR,
    },
    {
        "name": "Overdue work order",
        "standard": "Internal SOP",
        "condition": RuleCondition.WORK_ORDER_OVERDUE,
        "params": {},
        "severity": ViolationSeverity.WARNING,
    },
    {
        "name": "Missing equipment documentation",
        "standard": "ISO 9001",
        "condition": RuleCondition.MISSING_DOCUMENTATION,
        "params": {},
        "severity": ViolationSeverity.WARNING,
    },
]

# Work-order states that still count as "open" for overdue checks.
_WO_OPEN = {
    "draft", "pending_approval", "approved", "assigned",
    "scheduled", "in_progress", "waiting_parts", "waiting_approval",
}


def _aware(dt: datetime) -> datetime:
    """SQLite returns naive datetimes; treat stored times as UTC."""
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


class ComplianceService:
    """Rules engine + violation lifecycle + compliance analytics."""

    def __init__(
        self,
        rules: ComplianceRuleRepository,
        violations: ViolationRepository,
        equipment: EquipmentRepository,
        work_orders: WorkOrderRepository,
        documents: DocumentRepository,
    ) -> None:
        self.rules = rules
        self.violations = violations
        self.equipment = equipment
        self.work_orders = work_orders
        self.documents = documents

    def _now(self) -> datetime:
        return datetime.now(UTC)

    def _event(
        self, v: Violation, *, kind: str, actor_id: uuid.UUID | None,
        from_status: str | None = None, to_status: str | None = None, note: str | None = None,
    ) -> None:
        v.events.append(
            ViolationEvent(
                kind=kind, from_status=from_status, to_status=to_status,
                note=note, actor_id=actor_id, created_at=self._now(),
            )
        )

    # --- rule CRUD ------------------------------------------------------
    async def create_rule(
        self, organization_id: uuid.UUID, data: dict[str, Any]
    ) -> ComplianceRule:
        seq = await self.rules.count_for_org(organization_id) + 1
        rule = ComplianceRule(organization_id=organization_id, code=f"RULE-{seq:04d}", **data)
        return await self.rules.add(rule)

    async def get_rule(self, organization_id: uuid.UUID, rule_id: uuid.UUID) -> ComplianceRule:
        rule = await self.rules.get_for_org(rule_id, organization_id)
        if rule is None:
            raise NotFoundError("Compliance rule not found.")
        return rule

    async def update_rule(
        self, organization_id: uuid.UUID, rule_id: uuid.UUID, data: dict[str, Any]
    ) -> ComplianceRule:
        rule = await self.get_rule(organization_id, rule_id)
        for key, value in data.items():
            setattr(rule, key, value)
        return await self.rules.add(rule)

    async def delete_rule(self, organization_id: uuid.UUID, rule_id: uuid.UUID) -> None:
        if not await self.rules.delete_for_org(rule_id, organization_id):
            raise NotFoundError("Compliance rule not found.")

    async def list_rules(self, organization_id: uuid.UUID) -> list[ComplianceRule]:
        return list(await self.rules.list_for_org(organization_id, limit=1000, offset=0))

    async def seed_default_rules(self, organization_id: uuid.UUID) -> list[ComplianceRule]:
        return [await self.create_rule(organization_id, dict(r)) for r in DEFAULT_RULES]

    # --- rules engine ----------------------------------------------------
    async def evaluate(
        self, organization_id: uuid.UUID, *, actor_id: uuid.UUID | None = None
    ) -> dict[str, int]:
        """Run every enabled rule; create violations for new findings (idempotent)."""
        rules = await self.list_rules(organization_id)
        if not rules:
            rules = await self.seed_default_rules(organization_id)
        enabled = [r for r in rules if r.enabled]

        open_by_key = await self.violations.open_by_subject(organization_id)
        created = 0
        still_failing: set[str] = set()
        seen_this_run: set[str] = set()
        for rule in enabled:
            evaluator = _EVALUATORS.get(rule.condition)
            if evaluator is None:
                continue  # unknown condition type (forward-compat)
            for finding in await evaluator(self, organization_id, rule):
                key = f"{rule.id}:{finding['subject_ref']}"
                if key in open_by_key or key in seen_this_run:
                    still_failing.add(key)
                    continue
                await self._detect(organization_id, rule, finding, actor_id=actor_id)
                seen_this_run.add(key)  # guard against dup findings in one run
                still_failing.add(key)
                created += 1

        # Two-way sync: conditions that no longer hold (maintenance done,
        # equipment restored) close their violations automatically.
        auto_resolved = 0
        for key, v in open_by_key.items():
            if key in still_failing or not isinstance(v, Violation):
                continue
            v.status = ViolationStatus.CLOSED.value
            v.resolution = v.resolution or "Auto-closed: underlying condition cleared."
            self._event(v, kind="status_change", actor_id=actor_id,
                        to_status=v.status, note="Auto-closed by evaluation")
            await self.violations.add(v)
            auto_resolved += 1

        # Mirror maintenance progress: a violation whose equipment has a
        # scheduled/assigned WO shows as `assigned` (In Remediation); an active
        # WO promotes it to `in_progress`. Never demote.
        wo_rows = await self.work_orders.list_for_org(organization_id, limit=10_000, offset=0)
        eq_wo_status: dict[str, str] = {}  # equipment_id -> best status
        for wo in wo_rows:
            if wo.equipment_id is None:
                continue
            eid = str(wo.equipment_id)
            if wo.status in ("in_progress", "waiting_parts", "waiting_approval"):
                eq_wo_status[eid] = "in_progress"
            elif wo.status in ("assigned", "scheduled") and eq_wo_status.get(eid) != "in_progress":
                eq_wo_status[eid] = "assigned"
        _RANK = {ViolationStatus.DETECTED.value: 0, ViolationStatus.ASSIGNED.value: 1,
                 ViolationStatus.IN_PROGRESS.value: 2}
        # Re-fetch: violations created *this run* aren't in the pre-detection snapshot.
        current_open = await self.violations.open_by_subject(organization_id)
        for v in current_open.values():
            if not isinstance(v, Violation) or v.equipment_id is None:
                continue
            target = eq_wo_status.get(str(v.equipment_id))
            if target and v.status in _RANK and _RANK[target] > _RANK[v.status]:
                self._event(v, kind="status_change", actor_id=actor_id,
                            from_status=v.status, to_status=target,
                            note="Synced from maintenance work order")
                v.status = target
                await self.violations.add(v)

        open_total = sum(
            1 for v in await self.violations.list_for_org(organization_id, limit=10_000, offset=0)
            if v.status in OPEN_VIOLATION_STATUSES
        )
        return {
            "rules_evaluated": len(enabled),
            "violations_detected": created,
            "auto_resolved": auto_resolved,
            "open_total": open_total,
        }

    async def _detect(
        self, organization_id: uuid.UUID, rule: ComplianceRule,
        finding: dict[str, Any], *, actor_id: uuid.UUID | None,
    ) -> Violation:
        seq = await self.violations.next_sequence(organization_id)
        v = Violation(
            organization_id=organization_id,
            code=f"VIO-{seq:04d}",
            title=finding["title"],
            severity=rule.severity,
            standard=rule.standard,
            rule_id=rule.id,
            equipment_id=finding.get("equipment_id"),
            subject_ref=finding["subject_ref"],
            evidence=finding.get("evidence", {}),
            ai_summary=(
                f"Rule '{rule.name}' ({rule.standard}) flagged {finding['title']}. "
                f"Recommended action: {finding.get('recommendation', 'investigate and remediate')}."
            ),
        )
        v = await self.violations.add(v)
        self._event(v, kind="detected", actor_id=actor_id, to_status=v.status,
                    note=f"Detected by rule {rule.code}")
        # ponytail: KG link recorded as an event (same pattern as maintenance);
        # project violations as real graph nodes when the backend gains one.
        if v.equipment_id:
            self._event(
                v, kind="kg_link", actor_id=None,
                note=f"violates:{rule.id} on_equipment:{v.equipment_id}",
            )
        return await self.violations.add(v)

    # --- condition evaluators (one per RuleCondition) ---------------------
    async def _eval_equipment_status(
        self, organization_id: uuid.UUID, rule: ComplianceRule
    ) -> list[dict[str, Any]]:
        statuses = set(rule.params.get("statuses", ["offline"]))
        rows = await self.equipment.list_for_org(organization_id, limit=10_000, offset=0)
        return [
            {
                "subject_ref": f"equipment:{e.id}",
                "title": f"{rule.name}: {e.tag} — {e.name} is {e.status}",
                "equipment_id": e.id,
                "evidence": {"equipment_tag": e.tag, "status": e.status,
                             "criticality": e.criticality},
                "recommendation": "restore equipment to operational status or decommission",
            }
            for e in rows if e.status in statuses
        ]

    async def _eval_work_order_overdue(
        self, organization_id: uuid.UUID, rule: ComplianceRule
    ) -> list[dict[str, Any]]:
        types = set(rule.params.get("maintenance_types", []))
        now = self._now()
        rows = await self.work_orders.list_for_org(organization_id, limit=10_000, offset=0)
        return [
            {
                "subject_ref": f"work_order:{wo.id}",
                "title": f"{rule.name}: {wo.code} '{wo.title}' past due",
                "equipment_id": wo.equipment_id,
                "evidence": {"work_order": wo.code, "status": wo.status,
                             "due_date": wo.due_date.isoformat()},
                "recommendation": "complete or reschedule the overdue work order",
            }
            for wo in rows
            if wo.status in _WO_OPEN and wo.due_date and _aware(wo.due_date) < now
            and (not types or wo.maintenance_type in types)
        ]

    async def _eval_missing_documentation(
        self, organization_id: uuid.UUID, rule: ComplianceRule
    ) -> list[dict[str, Any]]:
        # ponytail: org-level check (assets exist, zero ready docs) — no
        # per-equipment document links exist yet; refine when they do.
        assets = await self.equipment.count_for_org(organization_id)
        ready_docs = await self.documents.count_for_org(
            organization_id, filters={"status": "ready"}
        )
        if assets > 0 and ready_docs == 0:
            return [{
                "subject_ref": "org",
                "title": f"{rule.name}: {assets} assets with no processed documentation",
                "evidence": {"asset_count": assets, "ready_documents": 0},
                "recommendation": "upload and process SOPs/manuals for plant assets",
            }]
        return []

    # --- violation lifecycle ----------------------------------------------
    async def get_violation(self, organization_id: uuid.UUID, vid: uuid.UUID) -> Violation:
        v = await self.violations.get_for_org(vid, organization_id)
        if v is None:
            raise NotFoundError("Violation not found.")
        return v

    async def list_violations(
        self, organization_id: uuid.UUID, *, limit: int, offset: int,
        filters: dict[str, Any] | None = None,
    ) -> tuple[list[Violation], int]:
        items = await self.violations.list_for_org(
            organization_id, limit=limit, offset=offset, filters=filters
        )
        total = await self.violations.count_for_org(organization_id, filters=filters)
        return list(items), total

    async def assign(
        self, organization_id: uuid.UUID, vid: uuid.UUID, *,
        assigned_to: uuid.UUID, actor_id: uuid.UUID,
        due_date: datetime | None = None, note: str | None = None,
    ) -> Violation:
        v = await self.get_violation(organization_id, vid)
        v.assigned_to = assigned_to
        if due_date is not None:
            v.due_date = due_date
        if v.status == ViolationStatus.DETECTED:
            from_status = v.status
            v.status = ViolationStatus.ASSIGNED.value
            self._event(v, kind="assignment", actor_id=actor_id,
                        from_status=from_status, to_status=v.status,
                        note=note or f"Assigned to {assigned_to}")
        else:
            self._event(v, kind="assignment", actor_id=actor_id,
                        note=note or f"Reassigned to {assigned_to}")
        return await self.violations.add(v)

    async def transition(
        self, organization_id: uuid.UUID, vid: uuid.UUID, *,
        to_status: str, actor_id: uuid.UUID,
        note: str | None = None, resolution: str | None = None,
    ) -> Violation:
        v = await self.get_violation(organization_id, vid)
        if v.status == to_status:
            return v
        if not can_transition_violation(v.status, to_status):
            raise ConflictError(f"Cannot move violation from '{v.status}' to '{to_status}'.")
        from_status = v.status
        v.status = to_status
        if resolution is not None:
            v.resolution = resolution
        self._event(v, kind="status_change", actor_id=actor_id,
                    from_status=from_status, to_status=to_status, note=note)
        return await self.violations.add(v)

    # --- analytics ---------------------------------------------------------
    async def analytics(self, organization_id: uuid.UUID) -> dict[str, Any]:
        rows = await self.violations.list_for_org(organization_id, limit=10_000, offset=0)
        open_rows = [v for v in rows if v.status in OPEN_VIOLATION_STATUSES]

        by_severity: dict[str, int] = {}
        by_status: dict[str, int] = {}
        by_standard: dict[str, int] = {}
        by_equipment: dict[str, int] = {}
        per_minute: dict[str, int] = {}
        for v in rows:
            by_status[v.status] = by_status.get(v.status, 0) + 1
            minute_key = _aware(v.created_at).strftime("%Y-%m-%d %H:%M")
            per_minute[minute_key] = per_minute.get(minute_key, 0) + 1
        for v in open_rows:
            by_severity[v.severity] = by_severity.get(v.severity, 0) + 1
            by_standard[v.standard] = by_standard.get(v.standard, 0) + 1
            if v.equipment_id:
                by_equipment[str(v.equipment_id)] = by_equipment.get(str(v.equipment_id), 0) + 1

        penalty = sum(SEVERITY_WEIGHT.get(v.severity, 0) for v in open_rows)
        score = max(0, 100 - penalty)
        high_risk = sorted(by_equipment.items(), key=lambda kv: kv[1], reverse=True)[:5]

        crit = by_severity.get(ViolationSeverity.CRITICAL.value, 0)
        summary = (
            f"Compliance score is {score}/100 with {len(open_rows)} open violation(s)"
            + (f", {crit} critical" if crit else "")
            + f". {len(high_risk)} equipment item(s) at elevated risk."
            if rows else
            "No violations recorded. Run a compliance evaluation to assess current state."
        )
        return {
            "score": score,
            "open_count": len(open_rows),
            "by_severity": by_severity,
            "by_status": by_status,
            "by_standard": by_standard,
            "total_violations": len(rows),
            "high_risk_equipment": [
                {"equipment_id": eid, "open_violations": n} for eid, n in high_risk
            ],
            "trend": dict(sorted(per_minute.items())),
            "ai_summary": summary,
        }


# Condition → evaluator dispatch (extend here for new condition *types*).
_EVALUATORS = {
    RuleCondition.EQUIPMENT_STATUS.value: ComplianceService._eval_equipment_status,
    RuleCondition.WORK_ORDER_OVERDUE.value: ComplianceService._eval_work_order_overdue,
    RuleCondition.MISSING_DOCUMENTATION.value: ComplianceService._eval_missing_documentation,
}
