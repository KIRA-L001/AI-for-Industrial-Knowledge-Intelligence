"""Knowledge graph service.

Projects the relational entity/relationship store (Phase 6) into the graph
backend (Neo4j) and exposes traversal/visualization views. Sync is idempotent
(MERGE semantics) — re-running reconciles the graph with the source of truth in
PostgreSQL, following the outbox-style projection in the architecture plan.
"""

from __future__ import annotations

import uuid

from app.ai.graph.backend import GraphBackend, GraphEdge, GraphNode, GraphView
from app.core.logging import get_logger
from app.repositories.knowledge import EntityRepository, RelationshipRepository

logger = get_logger("kira.graph")


class GraphService:
    """Builds and queries the per-organization knowledge graph."""

    def __init__(
        self,
        entities: EntityRepository,
        relationships: RelationshipRepository,
        backend: GraphBackend,
    ) -> None:
        self.entities = entities
        self.relationships = relationships
        self.backend = backend

    async def sync_org(self, organization_id: uuid.UUID) -> dict[str, int]:
        """Project document entities + live plant state into the graph.

        Document entities/relationships come from the knowledge store; live
        state (work orders, failures, technicians) is projected directly from
        the operational tables so Rebuild always reflects the current plant.
        """
        org = str(organization_id)
        # Stale live nodes (completed WOs, repaired equipment) must disappear —
        # clear and rebuild the whole projection (MERGE alone can't delete).
        await self.backend.clear_org(org)

        entities = await self.entities.list_for_org(organization_id, limit=10_000, offset=0)
        node_count = 0
        for ent in entities:
            await self.backend.upsert_node(
                org,
                GraphNode(
                    id=str(ent.id),
                    label=ent.entity_type,
                    name=ent.name,
                    properties={"normalized": ent.normalized},
                ),
            )
            node_count += 1

        relationships = await self.relationships.list_for_org(
            organization_id, limit=50_000, offset=0
        )
        edge_count = 0
        for rel in relationships:
            await self.backend.upsert_edge(
                org,
                GraphEdge(
                    source=str(rel.source_entity_id),
                    target=str(rel.target_entity_id),
                    rel_type=rel.rel_type,
                ),
            )
            edge_count += 1

        live = await self._sync_live_state(organization_id)
        logger.info("graph_synced", org=org,
                    nodes=node_count + live["nodes"], edges=edge_count + live["edges"])
        return {"nodes": node_count + live["nodes"], "edges": edge_count + live["edges"]}

    async def _sync_live_state(self, organization_id: uuid.UUID) -> dict[str, int]:
        """Project live equipment status, work orders, and technicians."""
        from sqlalchemy import select

        from app.models.equipment import Equipment
        from app.models.maintenance import WorkOrder
        from app.models.user import User

        org = str(organization_id)
        session = self.entities.session
        nodes = edges = 0

        # Map equipment tag -> document-entity node id (extracted tags are
        # normalized uppercase), so live edges attach to existing nodes.
        doc_entities = await self.entities.list_for_org(organization_id, limit=10_000, offset=0)
        tag_to_node = {e.normalized: str(e.id) for e in doc_entities if e.entity_type == "equipment"}

        equipment = (await session.execute(
            select(Equipment).where(Equipment.organization_id == organization_id)
        )).scalars().all()
        eq_node: dict[object, str] = {}
        for eq in equipment:
            node_id = tag_to_node.get(eq.tag.upper())
            if node_id is None:
                node_id = f"live-eq-{eq.id}"
                await self.backend.upsert_node(
                    org, GraphNode(id=node_id, label="equipment", name=eq.tag))
                nodes += 1
            eq_node[eq.id] = node_id
            # Non-operational equipment = a live failure node.
            if eq.status != "operational":
                fail_id = f"live-fail-{eq.id}"
                await self.backend.upsert_node(
                    org, GraphNode(id=fail_id, label="failure",
                                   name=f"{eq.tag} {eq.status}"))
                await self.backend.upsert_edge(
                    org, GraphEdge(source=fail_id, target=node_id, rel_type="affects"))
                nodes += 1
                edges += 1

        # Work orders (all history) + technicians they're assigned to.
        wos = (await session.execute(
            select(WorkOrder).where(WorkOrder.organization_id == organization_id)
        )).scalars().all()
        users = {u.id: u for u in (await session.execute(
            select(User).where(User.organization_id == organization_id)
        )).scalars().all()}
        tech_nodes: set[str] = set()
        for wo in wos:
            wo_id = f"live-wo-{wo.id}"
            await self.backend.upsert_node(
                org, GraphNode(id=wo_id, label="maintenance",
                               name=f"{wo.code} {wo.title[:40]}"))
            nodes += 1
            if wo.equipment_id in eq_node:
                await self.backend.upsert_edge(
                    org, GraphEdge(source=wo_id, target=eq_node[wo.equipment_id],
                                   rel_type="performed_on"))
                edges += 1
            if wo.assigned_to and wo.assigned_to in users:
                tech_id = f"live-tech-{wo.assigned_to}"
                if tech_id not in tech_nodes:
                    await self.backend.upsert_node(
                        org, GraphNode(id=tech_id, label="technician",
                                       name=users[wo.assigned_to].full_name))
                    tech_nodes.add(tech_id)
                    nodes += 1
                await self.backend.upsert_edge(
                    org, GraphEdge(source=tech_id, target=wo_id, rel_type="assigned_to"))
                edges += 1

        # Open compliance violations → compliance nodes linked to equipment.
        from app.models.compliance import Violation
        from app.models.enums import OPEN_VIOLATION_STATUSES

        violations = (await session.execute(
            select(Violation).where(Violation.organization_id == organization_id)
        )).scalars().all()
        for v in violations:
            if v.status not in OPEN_VIOLATION_STATUSES:
                continue
            vio_id = f"live-vio-{v.id}"
            await self.backend.upsert_node(
                org, GraphNode(id=vio_id, label="compliance",
                               name=f"{v.code} {v.severity}"))
            nodes += 1
            if v.equipment_id in eq_node:
                await self.backend.upsert_edge(
                    org, GraphEdge(source=vio_id, target=eq_node[v.equipment_id],
                                   rel_type="violates"))
                edges += 1

        return {"nodes": nodes, "edges": edges}

    async def overview(self, organization_id: uuid.UUID, limit: int = 100) -> GraphView:
        return await self.backend.overview(str(organization_id), limit=limit)

    async def neighbors(
        self, organization_id: uuid.UUID, entity_id: uuid.UUID, depth: int = 1
    ) -> GraphView:
        return await self.backend.neighbors(str(organization_id), str(entity_id), depth=depth)
