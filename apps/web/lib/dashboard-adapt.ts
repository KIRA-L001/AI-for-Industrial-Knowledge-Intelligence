/** Pure adapters mapping backend DTOs to dashboard widget shapes. */

import type { Equipment } from "@/lib/hooks/use-catalog";
import type { DocumentRecord } from "@/lib/hooks/use-documents";
import type { GraphView } from "@/lib/hooks/use-graph";
import type { DocItem, EquipmentItem, Status } from "@/lib/mock/dashboard";

/** Backend EquipmentStatus enum → traffic-light Status used by widgets. */
export function toStatus(backend: string): Status {
  switch (backend) {
    case "operational":
      return "operational";
    case "offline":
    case "decommissioned":
      return "critical";
    default: // maintenance, degraded, unknown
      return "warning";
  }
}

// ponytail: no health column in the backend yet — derive a coarse score from
// status so health bars render. Replace with a real telemetry field when it exists.
const HEALTH_BY_STATUS: Record<string, number> = {
  operational: 94,
  degraded: 68,
  maintenance: 75,
  offline: 32,
  decommissioned: 12,
};

export function deriveHealth(status: string): number {
  return HEALTH_BY_STATUS[status] ?? 60;
}

export function toEquipmentItem(e: Equipment): EquipmentItem {
  return {
    id: e.id,
    name: e.name,
    type: e.equipment_type ?? "Equipment",
    status: toStatus(e.status),
    health: deriveHealth(e.status),
    lastMaintenance: "—",
    nextMaintenance: "—",
  };
}

/** "3h ago" / "2d ago" from an ISO timestamp. `now` injectable for testing. */
export function relTime(iso: string, now: number = Date.now()): string {
  const diff = now - new Date(iso).getTime();
  const min = Math.round(diff / 60_000);
  if (min < 1) return "just now";
  if (min < 60) return `${min}m ago`;
  const h = Math.round(min / 60);
  if (h < 24) return `${h}h ago`;
  return `${Math.round(h / 24)}d ago`;
}

export function toDocItem(d: DocumentRecord, now?: number): DocItem {
  const ext = d.filename.includes(".") ? d.filename.split(".").pop()!.toUpperCase() : d.content_type;
  return { id: d.id, name: d.filename, type: ext, updated: relTime(d.created_at, now) };
}

/** Deterministic circular layout for the mini graph (backend has no coords). */
export function layoutGraph(view: GraphView, max = 8) {
  const nodes = view.nodes.slice(0, max);
  const ids = new Set(nodes.map((n) => n.id));
  const placed = nodes.map((n, i) => {
    // Single node centered; otherwise spread on a circle.
    const angle = (i / nodes.length) * Math.PI * 2 - Math.PI / 2;
    return {
      id: n.id,
      label: n.name || n.label,
      kind: (n.label || "equipment").toLowerCase(),
      x: nodes.length === 1 ? 50 : 50 + Math.cos(angle) * 34,
      y: nodes.length === 1 ? 50 : 50 + Math.sin(angle) * 34,
    };
  });
  const edges = view.edges
    .filter((e) => ids.has(e.source) && ids.has(e.target))
    .map((e) => [e.source, e.target] as [string, string]);
  return { nodes: placed, edges };
}
