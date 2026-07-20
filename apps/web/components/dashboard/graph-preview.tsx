"use client";

import { Network } from "lucide-react";

import { EmptyState } from "./states";

const KIND_COLOR: Record<string, string> = {
  equipment: "#3b82f6",
  component: "#8b5cf6",
  document: "#10b981",
  maintenance: "#f59e0b",
  failure: "#ef4444",
  sop: "#f97316",
  entity: "#3b82f6",
};

const LEGEND = [
  ["Equipment", KIND_COLOR.equipment],
  ["Technician", KIND_COLOR.component],
  ["Document", KIND_COLOR.document],
  ["Failure", KIND_COLOR.failure],
] as const;

export interface GraphNodeXY {
  id: string;
  label: string;
  kind: string;
  x: number;
  y: number;
}

/** Static SVG mini knowledge-graph rendered from laid-out nodes/edges. */
export function GraphPreview({
  nodes,
  edges,
}: {
  nodes: GraphNodeXY[];
  edges: [string, string][];
}) {
  if (nodes.length === 0) {
    return <EmptyState icon={Network} title="No graph data yet" description="Sync the knowledge graph to see connections." />;
  }
  const byId = Object.fromEntries(nodes.map((n) => [n.id, n]));

  return (
    <div className="relative overflow-hidden rounded-lg border border-border bg-gradient-to-br from-slate-900 to-slate-950">
      <svg viewBox="0 0 100 100" className="h-56 w-full" preserveAspectRatio="xMidYMid meet">
        {edges.map(([a, b], i) => (
          <line
            key={i}
            x1={byId[a]!.x}
            y1={byId[a]!.y}
            x2={byId[b]!.x}
            y2={byId[b]!.y}
            stroke="#334155"
            strokeWidth={0.4}
          />
        ))}
        {nodes.map((n) => (
          <g key={n.id}>
            <circle cx={n.x} cy={n.y} r={2.6} fill={KIND_COLOR[n.kind] ?? "#64748b"}>
              <animate attributeName="r" values="2.6;3;2.6" dur="3s" repeatCount="indefinite" />
            </circle>
            <text x={n.x} y={n.y - 4} textAnchor="middle" fontSize={2.6} fill="#cbd5e1">
              {n.label}
            </text>
          </g>
        ))}
      </svg>
      <div className="absolute right-3 top-3 space-y-1 rounded-md bg-slate-900/70 p-2 backdrop-blur">
        {LEGEND.map(([label, color]) => (
          <div key={label} className="flex items-center gap-1.5 text-[10px] text-slate-300">
            <span className="h-2 w-2 rounded-full" style={{ background: color }} />
            {label}
          </div>
        ))}
      </div>
    </div>
  );
}
