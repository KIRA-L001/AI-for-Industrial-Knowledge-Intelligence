"""Seed a rich demo knowledge graph (all node types, connected).

Run inside the backend container (org slug as arg, default 'kira'):
    docker exec -i kira-backend-1 python - kira < samples/seed_graph.py

Idempotent: entities are get-or-created by (org, normalized, type); the
final graph sync uses MERGE semantics in Neo4j.
"""

import asyncio
import sys

from sqlalchemy import select

from app.ai.graph.backend import get_graph_backend
from app.db.session import SessionFactory
from app.models.knowledge import Entity, Relationship
from app.models.organization import Organization
from app.repositories.knowledge import EntityRepository, RelationshipRepository
from app.services.graph import GraphService

# name -> entity_type
ENTITIES: dict[str, str] = {
    # equipment
    "P-101 Crude Feed Pump": "equipment",
    "C-200 Recycle Gas Compressor": "equipment",
    "T-500 Distillation Column": "equipment",
    "V-2003 Knockout Drum": "equipment",
    "PSV-4501 Safety Valve": "equipment",
    # components
    "Mechanical Seal": "component",
    "Impeller": "component",
    "Bearing Assembly": "component",
    "Compressor Rotor": "component",
    "Valve Spring": "component",
    "Tray Section 12": "component",
    # maintenance
    "WO-1042 Seal Replacement": "maintenance",
    "WO-1043 Bearing Inspection": "maintenance",
    "WO-1101 Rotor Balancing": "maintenance",
    "PM-77 Quarterly Lubrication": "maintenance",
    # failures
    "Seal Leak Failure": "failure",
    "Bearing Wear": "failure",
    "Rotor Imbalance": "failure",
    "Overpressure Event": "failure",
    # compliance standards
    "API 610": "standard",
    "ASME VIII": "standard",
    "OSHA PSM": "standard",
    "ISO 14224": "standard",
}

# (source name, rel_type, target name)
EDGES: list[tuple[str, str, str]] = [
    # equipment → components
    ("P-101 Crude Feed Pump", "has_component", "Mechanical Seal"),
    ("P-101 Crude Feed Pump", "has_component", "Impeller"),
    ("P-101 Crude Feed Pump", "has_component", "Bearing Assembly"),
    ("C-200 Recycle Gas Compressor", "has_component", "Compressor Rotor"),
    ("C-200 Recycle Gas Compressor", "has_component", "Bearing Assembly"),
    ("PSV-4501 Safety Valve", "has_component", "Valve Spring"),
    ("T-500 Distillation Column", "has_component", "Tray Section 12"),
    # failures → components/equipment
    ("Seal Leak Failure", "occurred_on", "Mechanical Seal"),
    ("Bearing Wear", "occurred_on", "Bearing Assembly"),
    ("Rotor Imbalance", "occurred_on", "Compressor Rotor"),
    ("Overpressure Event", "occurred_on", "V-2003 Knockout Drum"),
    # maintenance → failures/equipment
    ("WO-1042 Seal Replacement", "resolves", "Seal Leak Failure"),
    ("WO-1043 Bearing Inspection", "resolves", "Bearing Wear"),
    ("WO-1101 Rotor Balancing", "resolves", "Rotor Imbalance"),
    ("WO-1042 Seal Replacement", "performed_on", "P-101 Crude Feed Pump"),
    ("WO-1101 Rotor Balancing", "performed_on", "C-200 Recycle Gas Compressor"),
    ("PM-77 Quarterly Lubrication", "performed_on", "P-101 Crude Feed Pump"),
    ("PM-77 Quarterly Lubrication", "performed_on", "C-200 Recycle Gas Compressor"),
    # standards → equipment
    ("API 610", "applies_to", "P-101 Crude Feed Pump"),
    ("ASME VIII", "applies_to", "V-2003 Knockout Drum"),
    ("ASME VIII", "applies_to", "PSV-4501 Safety Valve"),
    ("OSHA PSM", "applies_to", "C-200 Recycle Gas Compressor"),
    ("ISO 14224", "applies_to", "T-500 Distillation Column"),
]


async def main(slug: str) -> None:
    async with SessionFactory() as session:
        org = (
            await session.execute(select(Organization).where(Organization.slug == slug))
        ).scalar_one_or_none()
        if org is None:
            print(f"organization slug {slug!r} not found")
            sys.exit(1)

        ids: dict[str, object] = {}
        for name, etype in ENTITIES.items():
            norm = name.lower()
            existing = (
                await session.execute(
                    select(Entity).where(
                        Entity.organization_id == org.id,
                        Entity.normalized == norm,
                        Entity.entity_type == etype,
                    )
                )
            ).scalar_one_or_none()
            if existing is None:
                existing = Entity(
                    organization_id=org.id, name=name, entity_type=etype, normalized=norm
                )
                session.add(existing)
                await session.flush()
            ids[name] = existing.id

        created = 0
        for src, rel, tgt in EDGES:
            dup = (
                await session.execute(
                    select(Relationship).where(
                        Relationship.organization_id == org.id,
                        Relationship.source_entity_id == ids[src],
                        Relationship.target_entity_id == ids[tgt],
                        Relationship.rel_type == rel,
                    )
                )
            ).scalar_one_or_none()
            if dup is None:
                session.add(
                    Relationship(
                        organization_id=org.id,
                        source_entity_id=ids[src],
                        target_entity_id=ids[tgt],
                        rel_type=rel,
                    )
                )
                created += 1
        await session.commit()
        print(f"entities: {len(ids)} · new relationships: {created}")

        svc = GraphService(
            EntityRepository(session), RelationshipRepository(session), get_graph_backend()
        )
        result = await svc.sync_org(org.id)
        print(f"graph synced: {result}")


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "kira"))
