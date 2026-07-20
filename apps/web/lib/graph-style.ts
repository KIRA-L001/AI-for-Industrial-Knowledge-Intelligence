/** Pure styling + metrics helpers for the knowledge-graph canvas. */

import type { GraphEdge, GraphNode, GraphView } from "@/lib/hooks/use-graph";

/** Neon color per node type (backend `label`). Covers all declared entity types;
 *  unknown labels fall back to slate. */
export const NODE_COLORS = {
  equipment: "#3b82f6", // blue
  component: "#22d3ee", // cyan
  sensor: "#22c55e", // green
  maintenance: "#f97316", // orange
  failure: "#ef4444", // red
  document: "#a855f7", // purple
  sop: "#8b5cf6", // violet
  standard: "#eab308", // yellow (compliance)
  compliance: "#eab308",
  insight: "#ec4899", // pink (AI insights)
  technician: "#f8fafc", // white
  plant: "#6366f1", // indigo
  area: "#38bdf8", // sky
  line: "#14b8a6", // teal (production line)
  work_order: "#f59e0b", // amber
  prediction: "#d946ef", // magenta
} as const;

export const FALLBACK_COLOR = "#64748b";

export function nodeColor(label: string): string {
  return (NODE_COLORS as Record<string, string>)[label.toLowerCase()] ?? FALLBACK_COLOR;
}

/** AI-generated relationships get a distinct glowing/dashed treatment. */
const AI_RELS = new Set(["predicts", "generated_by_ai", "related_to", "suggests", "infers"]);

export function isAiEdge(relType: string): boolean {
  const r = relType.toLowerCase();
  // Word-boundary check: substring `.includes("ai")` misfires on "contains".
  return AI_RELS.has(r) || r.endsWith("_ai") || r.startsWith("ai_") || r.includes("predict");
}

/** Node degree (number of incident edges), keyed by node id. */
export function degrees(view: GraphView): Map<string, number> {
  const deg = new Map<string, number>();
  for (const n of view.nodes) deg.set(n.id, 0);
  for (const e of view.edges) {
    deg.set(e.source, (deg.get(e.source) ?? 0) + 1);
    deg.set(e.target, (deg.get(e.target) ?? 0) + 1);
  }
  return deg;
}

/** Node radius scaled by importance (degree), clamped for readability. */
export function nodeRadius(degree: number): number {
  return Math.min(3 + Math.sqrt(degree) * 2.2, 14);
}

/** The N most-connected nodes (critical assets / hubs). */
export function topConnected(view: GraphView, n = 5): string[] {
  return [...degrees(view).entries()]
    .sort((a, b) => b[1] - a[1])
    .slice(0, n)
    .filter(([, d]) => d > 0)
    .map(([id]) => id);
}

/** Case-insensitive substring match over node name/label for search. */
export function matchNodes(view: GraphView, query: string): Set<string> {
  const q = query.trim().toLowerCase();
  if (!q) return new Set();
  return new Set(
    view.nodes
      .filter((n) => n.name.toLowerCase().includes(q) || n.label.toLowerCase().includes(q))
      .map((n) => n.id),
  );
}

/** Merge a neighborhood view into an existing one (incremental expansion). */
export function mergeView(base: GraphView, extra: GraphView): GraphView {
  const nodeById = new Map<string, GraphNode>(base.nodes.map((n) => [n.id, n]));
  for (const n of extra.nodes) nodeById.set(n.id, n);
  const edgeKey = (e: GraphEdge) => `${e.source}->${e.target}:${e.rel_type}`;
  const edges = new Map<string, GraphEdge>(base.edges.map((e) => [edgeKey(e), e]));
  for (const e of extra.edges) edges.set(edgeKey(e), e);
  return { nodes: [...nodeById.values()], edges: [...edges.values()] };
}
