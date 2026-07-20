"use client";

import { ArrowRight, ShieldAlert, Trash2 } from "lucide-react";

import { Panel, PriorityBadge, Reveal } from "@/components/dashboard/primitives";
import { Button } from "@/components/ui/button";
import {
  useDeleteViolation,
  useTransitionViolation,
  type Violation,
  type ViolationStatus,
} from "@/lib/hooks/use-compliance";
import { cn } from "@/lib/utils";

// Kanban lanes group the 7 lifecycle states into 4 columns.
const LANES: { title: string; statuses: ViolationStatus[] }[] = [
  { title: "Detected", statuses: ["detected"] },
  { title: "In Remediation", statuses: ["assigned", "in_progress"] },
  { title: "Awaiting Verification", statuses: ["resolved", "verified"] },
  { title: "Closed", statuses: ["closed", "dismissed"] },
];

// Primary "advance" happy-path (backend enforces the full state machine).
const NEXT: Partial<Record<ViolationStatus, ViolationStatus>> = {
  detected: "assigned",
  assigned: "in_progress",
  in_progress: "resolved",
  resolved: "verified",
  verified: "closed",
};

const NEXT_LABEL: Partial<Record<ViolationStatus, string>> = {
  detected: "Assign",
  assigned: "Start",
  in_progress: "Resolve",
  resolved: "Verify",
  verified: "Close",
};

export function ViolationBoard({ violations }: { violations: Violation[] }) {
  const transition = useTransitionViolation();
  const del = useDeleteViolation();

  return (
    <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
      {LANES.map((lane, i) => {
        const items = violations.filter((v) => lane.statuses.includes(v.status));
        return (
          <Reveal key={lane.title} delay={i * 0.05}>
            <Panel title={`${lane.title} (${items.length})`} className="h-full">
              <div className="max-h-[600px] space-y-2 overflow-y-auto pr-1">
                {items.length === 0 ? (
                  <p className="py-6 text-center text-xs text-muted-foreground">Nothing here.</p>
                ) : (
                  items.map((v) => {
                    const next = NEXT[v.status];
                    return (
                      <div
                        key={v.id}
                        className="rounded-lg border border-border p-3 transition-colors hover:bg-accent/50"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono text-[11px] text-muted-foreground">{v.code}</span>
                          <div className="flex items-center gap-1">
                            <PriorityBadge priority={severity(v.severity)} />
                            <button
                              aria-label="Delete violation"
                              title="Delete"
                              disabled={del.isPending}
                              onClick={() => {
                                if (window.confirm(`Delete ${v.code}? This cannot be undone.`)) {
                                  del.mutate(v.id);
                                }
                              }}
                              className="rounded p-1 text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive disabled:opacity-50"
                            >
                              <Trash2 className="h-3 w-3" />
                            </button>
                          </div>
                        </div>
                        <p className="mt-1 line-clamp-2 text-sm font-medium">{v.title}</p>
                        <p className="mt-1 flex items-center gap-1 text-xs text-muted-foreground">
                          <ShieldAlert className="h-3 w-3" />
                          {v.standard}
                        </p>
                        {next && (
                          <Button
                            size="sm"
                            variant="outline"
                            className="mt-2 h-7 w-full gap-1 text-xs"
                            disabled={transition.isPending}
                            onClick={() =>
                              transition.mutate({
                                id: v.id,
                                to_status: next,
                                resolution: next === "resolved" ? "Resolved from board" : undefined,
                              })
                            }
                          >
                            {NEXT_LABEL[v.status]}
                            <ArrowRight className={cn("h-3 w-3", transition.isPending && "animate-pulse")} />
                          </Button>
                        )}
                      </div>
                    );
                  })
                )}
              </div>
            </Panel>
          </Reveal>
        );
      })}
    </div>
  );
}

// Map violation severity to the dashboard's low/medium/high badge.
function severity(s: string): "low" | "medium" | "high" {
  if (s === "critical" || s === "major") return "high";
  if (s === "info") return "low";
  return "medium";
}
