"use client";

import dynamic from "next/dynamic";
import { Maximize, Pause, Play, RefreshCw, Search } from "lucide-react";
import { useCallback, useMemo, useRef, useState } from "react";

import type { GraphCanvasHandle } from "@/components/graph/graph-canvas";
import { NodeDrawer, neighborsOf } from "@/components/graph/node-drawer";
import { Button } from "@/components/ui/button";
import { NODE_COLORS, matchNodes, mergeView, topConnected } from "@/lib/graph-style";
import type { GraphView } from "@/lib/hooks/use-graph";
import { useGraph, useGraphNeighbors, useSyncGraph } from "@/lib/hooks/use-graph";
import { cn } from "@/lib/utils";

// Canvas graph touches window/canvas → client-only, no SSR.
const GraphCanvas = dynamic(
  () => import("@/components/graph/graph-canvas").then((m) => m.GraphCanvas),
  { ssr: false, loading: () => <CanvasSkeleton /> },
);

const LEGEND: [string, string][] = [
  ["Equipment", NODE_COLORS.equipment],
  ["Technician", NODE_COLORS.technician],
  ["Maintenance", NODE_COLORS.maintenance],
  ["Failure", NODE_COLORS.failure],
  ["Compliance", NODE_COLORS.standard],
  ["AI Insight", NODE_COLORS.insight],
];

export default function GraphPage() {
  const { data, isLoading } = useGraph();
  const sync = useSyncGraph();
  const neighbors = useGraphNeighbors();

  const [expanded, setExpanded] = useState<GraphView | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [frozen, setFrozen] = useState(false);
  const handle = useRef<GraphCanvasHandle | null>(null);

  // Base view merged with any lazily-expanded neighborhoods.
  const view: GraphView = useMemo(() => {
    const base = data ?? { nodes: [], edges: [] };
    return expanded ? mergeView(base, expanded) : base;
  }, [data, expanded]);

  const highlighted = useMemo(() => matchNodes(view, query), [view, query]);
  const selected = view.nodes.find((n) => n.id === selectedId) ?? null;
  const drawerNeighbors = selected ? neighborsOf(view, selected.id) : [];

  const expand = useCallback(
    async (id: string) => {
      const result = await neighbors.mutateAsync(id);
      setExpanded((prev) => (prev ? mergeView(prev, result) : result));
    },
    [neighbors],
  );

  const focus = useCallback((id: string) => handle.current?.focusNode(id), []);

  const runSearch = () => {
    const first = [...matchNodes(view, query)][0];
    if (first) focus(first);
  };

  return (
    <div className="relative h-[calc(100vh-7rem)] overflow-hidden rounded-xl border border-white/10 bg-[#04060d]">
      {/* subtle grid */}
      <div className="pointer-events-none absolute inset-0 bg-grid opacity-[0.15]" />

      {/* top bar */}
      <div className="absolute inset-x-0 top-0 z-10 flex flex-wrap items-center gap-3 p-4">
        <div>
          <h1 className="text-lg font-semibold tracking-tight text-white">Network Intelligence</h1>
          <p className="text-xs text-slate-400">
            {view.nodes.length} entities · {view.edges.length} relationships
          </p>
        </div>

        <div className="relative ml-auto flex items-center">
          <Search className="pointer-events-none absolute left-3 h-4 w-4 text-slate-500" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && runSearch()}
            placeholder="Search the graph…"
            className="h-9 w-56 rounded-lg border border-white/10 bg-white/5 pl-9 pr-3 text-sm text-white outline-none placeholder:text-slate-500 focus:border-primary"
          />
        </div>

        <div className="flex items-center gap-1.5">
          <IconBtn label={frozen ? "Resume" : "Freeze"} onClick={() => setFrozen((f) => !f)}>
            {frozen ? <Play className="h-4 w-4" /> : <Pause className="h-4 w-4" />}
          </IconBtn>
          <IconBtn label="Focus critical asset" onClick={() => focus(topConnected(view, 1)[0] ?? "")}>
            <Maximize className="h-4 w-4" />
          </IconBtn>
          <Button
            size="sm"
            variant="outline"
            className="gap-1.5 border-white/15 bg-white/5 text-white hover:bg-white/10"
            onClick={() => sync.mutate()}
            disabled={sync.isPending}
          >
            <RefreshCw className={cn("h-3.5 w-3.5", sync.isPending && "animate-spin")} />
            {sync.isPending ? "Syncing…" : "Rebuild"}
          </Button>
        </div>
      </div>

      {/* canvas */}
      {isLoading ? (
        <CanvasSkeleton />
      ) : view.nodes.length === 0 ? (
        <div className="flex h-full items-center justify-center text-center">
          <div>
            <p className="text-sm text-slate-300">The graph is empty.</p>
            <p className="text-xs text-slate-500">
              Analyze documents, then Rebuild to project the graph.
            </p>
          </div>
        </div>
      ) : (
        <GraphCanvas
          view={view}
          highlighted={highlighted}
          frozen={frozen}
          onSelect={setSelectedId}
          onExpand={expand}
          canvasRef={(h) => (handle.current = h)}
        />
      )}

      {/* legend */}
      <div className="absolute bottom-4 left-4 z-10 grid grid-cols-2 gap-x-4 gap-y-1 rounded-lg border border-white/10 bg-black/40 p-3 backdrop-blur">
        {LEGEND.map(([label, color]) => (
          <div key={label} className="flex items-center gap-1.5 text-[11px] text-slate-300">
            <span
              className="h-2 w-2 rounded-full"
              style={{ background: color, boxShadow: `0 0 6px ${color}` }}
            />
            {label}
          </div>
        ))}
      </div>

      <NodeDrawer
        node={selected}
        neighbors={drawerNeighbors}
        onClose={() => setSelectedId(null)}
        onFocus={() => selected && focus(selected.id)}
        onExpand={() => selected && expand(selected.id)}
      />
    </div>
  );
}

function IconBtn({
  label,
  onClick,
  children,
}: {
  label: string;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <button
      title={label}
      aria-label={label}
      onClick={onClick}
      className="grid h-9 w-9 place-items-center rounded-lg border border-white/10 bg-white/5 text-slate-300 transition-colors hover:bg-white/10 hover:text-white"
    >
      {children}
    </button>
  );
}

function CanvasSkeleton() {
  return (
    <div className="flex h-full items-center justify-center">
      <div className="h-6 w-6 animate-spin rounded-full border-2 border-white/20 border-t-primary" />
    </div>
  );
}
