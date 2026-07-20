"use client";

import { AnimatePresence, motion } from "framer-motion";
import { Boxes, Maximize2, Network, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { GraphNode, GraphView } from "@/lib/hooks/use-graph";
import { nodeColor } from "@/lib/graph-style";
import { cn } from "@/lib/utils";

export interface NodeNeighbor {
  id: string;
  name: string;
  label: string;
  rel: string;
}

/** Right-hand details drawer for the selected node. Shows the real graph fields
 *  (name, type, properties, relationships); richer per-node metrics (health,
 *  risk, compliance) render when the backend supplies them. */
export function NodeDrawer({
  node,
  neighbors,
  onClose,
  onFocus,
  onExpand,
}: {
  node: GraphNode | null;
  neighbors: NodeNeighbor[];
  onClose: () => void;
  onFocus: () => void;
  onExpand: () => void;
}) {
  return (
    <AnimatePresence>
      {node && (
        <motion.aside
          key={node.id}
          initial={{ x: 360, opacity: 0 }}
          animate={{ x: 0, opacity: 1 }}
          exit={{ x: 360, opacity: 0 }}
          transition={{ type: "spring", stiffness: 320, damping: 34 }}
          className="absolute right-0 top-0 z-20 flex h-full w-80 flex-col border-l border-white/10 bg-slate-950/80 backdrop-blur-xl"
        >
          <div className="flex items-start justify-between p-4">
            <div className="flex items-center gap-3">
              <span
                className="mt-1 h-3 w-3 shrink-0 rounded-full"
                style={{ background: nodeColor(node.label), boxShadow: `0 0 10px ${nodeColor(node.label)}` }}
              />
              <div className="min-w-0">
                <h2 className="truncate text-base font-semibold text-white">{node.name}</h2>
                <p className="text-xs capitalize text-slate-400">{node.label.replace(/_/g, " ")}</p>
              </div>
            </div>
            <button onClick={onClose} aria-label="Close" className="text-slate-400 hover:text-white">
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="flex gap-2 px-4 pb-3">
            <Button size="sm" variant="outline" className="flex-1 gap-1.5 border-white/15 bg-white/5 text-white hover:bg-white/10" onClick={onFocus}>
              <Maximize2 className="h-3.5 w-3.5" /> Focus
            </Button>
            <Button size="sm" variant="outline" className="flex-1 gap-1.5 border-white/15 bg-white/5 text-white hover:bg-white/10" onClick={onExpand}>
              <Network className="h-3.5 w-3.5" /> Expand
            </Button>
          </div>

          <div className="flex-1 space-y-5 overflow-y-auto px-4 pb-6">
            <Section title="Overview">
              <Row label="Connections" value={String(neighbors.length)} />
              {Object.entries(node.properties ?? {}).map(([k, v]) => (
                <Row key={k} label={k.replace(/_/g, " ")} value={String(v)} />
              ))}
            </Section>

            <Section title={`Relationships (${neighbors.length})`}>
              {neighbors.length === 0 ? (
                <p className="text-xs text-slate-500">No connected nodes loaded. Use Expand.</p>
              ) : (
                <ul className="space-y-1.5">
                  {neighbors.map((nb) => (
                    <li key={nb.id + nb.rel} className="flex items-center gap-2 text-xs">
                      <span className="h-2 w-2 shrink-0 rounded-full" style={{ background: nodeColor(nb.label) }} />
                      <span className="text-slate-400">{nb.rel.replace(/_/g, " ")}</span>
                      <span className="truncate font-medium text-slate-200">{nb.name}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Section>
          </div>
        </motion.aside>
      )}
    </AnimatePresence>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div>
      <h3 className="mb-2 flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
        <Boxes className="h-3 w-3" /> {title}
      </h3>
      <div className="space-y-1.5">{children}</div>
    </div>
  );
}

function Row({ label, value, className }: { label: string; value: string; className?: string }) {
  return (
    <div className={cn("flex items-center justify-between gap-3 text-xs", className)}>
      <span className="capitalize text-slate-400">{label}</span>
      <span className="truncate font-medium text-slate-200">{value}</span>
    </div>
  );
}

/** Derive drawer neighbor rows from a graph view relative to a node id. */
export function neighborsOf(view: GraphView, nodeId: string): NodeNeighbor[] {
  const byId = new Map(view.nodes.map((n) => [n.id, n]));
  const out: NodeNeighbor[] = [];
  for (const e of view.edges) {
    if (e.source === nodeId && byId.has(e.target)) {
      const n = byId.get(e.target)!;
      out.push({ id: n.id, name: n.name, label: n.label, rel: e.rel_type });
    } else if (e.target === nodeId && byId.has(e.source)) {
      const n = byId.get(e.source)!;
      out.push({ id: n.id, name: n.name, label: n.label, rel: e.rel_type });
    }
  }
  return out;
}
