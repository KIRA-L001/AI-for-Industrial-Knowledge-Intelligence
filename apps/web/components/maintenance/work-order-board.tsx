"use client";

import { ArrowRight, Clock, Trash2 } from "lucide-react";
import { useState } from "react";

import { Panel, PriorityBadge, Reveal } from "@/components/dashboard/primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Modal } from "@/components/ui/modal";
import {
  useAssignWorkOrder,
  useDeleteWorkOrder,
  useTransitionWorkOrder,
  type WorkOrder,
  type WorkOrderStatus,
} from "@/lib/hooks/use-maintenance";
import { useAdminUsers } from "@/lib/hooks/use-settings";
import { hasPermission, usePermissions } from "@/lib/hooks/use-permissions";
import { cn } from "@/lib/utils";

const LANES: { title: string; statuses: WorkOrderStatus[] }[] = [
  { title: "Backlog", statuses: ["draft", "pending_approval", "approved"] },
  { title: "Scheduled", statuses: ["assigned", "scheduled"] },
  { title: "Active", statuses: ["in_progress", "waiting_parts", "waiting_approval"] },
  { title: "Done", statuses: ["completed", "closed"] },
];

const NEXT: Partial<Record<WorkOrderStatus, WorkOrderStatus>> = {
  draft: "pending_approval",
  pending_approval: "approved",
  approved: "assigned",      // triggers the assign popup
  assigned: "in_progress",
  scheduled: "in_progress",
  in_progress: "completed",  // triggers the complete popup
  completed: "closed",
};

const NEXT_LABEL: Partial<Record<WorkOrderStatus, string>> = {
  draft: "Submit",
  pending_approval: "Approve",
  approved: "Assign →",
  assigned: "Start",
  scheduled: "Start",
  in_progress: "Complete",
  completed: "Close",
};

export function WorkOrderBoard({ workOrders }: { workOrders: WorkOrder[] }) {
  const transition = useTransitionWorkOrder();
  const del = useDeleteWorkOrder();
  const assign = useAssignWorkOrder();
  const { data: perms } = usePermissions();
  const canAssign = hasPermission(perms?.permissions, "users.read");
  const { data: users } = useAdminUsers(canAssign);

  const [completing, setCompleting] = useState<string | null>(null);
  const [assigning, setAssigning] = useState<string | null>(null);
  const [minutes, setMinutes] = useState("");
  const [cost, setCost] = useState("");
  const [assignedTo, setAssignedTo] = useState("");

  const activeEngineers = (users ?? []).filter((u) => u.is_active);

  function handleAdvance(wo: WorkOrder, next: WorkOrderStatus) {
    if (next === "completed") {
      setCompleting(wo.id);
      setMinutes("");
      setCost("");
    } else if (next === "assigned") {
      setAssigning(wo.id);
      setAssignedTo("");
    } else {
      transition.mutate({ id: wo.id, to_status: next });
    }
  }

  function submitComplete(id: string) {
    transition.mutate({
      id,
      to_status: "completed",
      actual_minutes: minutes ? parseInt(minutes, 10) : undefined,
      final_cost: cost ? parseFloat(cost) : undefined,
    });
    setCompleting(null);
  }

  return (
    <>
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
        {LANES.map((lane, i) => {
          const items = workOrders.filter((w) => lane.statuses.includes(w.status));
          return (
            <Reveal key={lane.title} delay={i * 0.05}>
              <Panel title={`${lane.title} (${items.length})`} className="flex flex-col">
                <div className="max-h-[30rem] overflow-y-auto space-y-2 pr-0.5">
                  {items.length === 0 ? (
                    <p className="py-6 text-center text-xs text-muted-foreground">Nothing here.</p>
                  ) : (
                    items.map((wo) => {
                      const next = NEXT[wo.status];
                      return (
                        <div
                          key={wo.id}
                          className="rounded-lg border border-border p-3 transition-colors hover:bg-accent/50"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="font-mono text-[11px] text-muted-foreground">{wo.code}</span>
                            <div className="flex items-center gap-1">
                              <PriorityBadge priority={priority(wo.priority)} />
                              <button
                                aria-label="Delete work order"
                                title="Delete"
                                disabled={del.isPending}
                                onClick={() => {
                                  if (window.confirm(`Delete ${wo.code}? This cannot be undone.`)) {
                                    del.mutate(wo.id);
                                  }
                                }}
                                className="rounded p-1 text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive disabled:opacity-50"
                              >
                                <Trash2 className="h-3 w-3" />
                              </button>
                            </div>
                          </div>
                          <p className="mt-1 truncate text-sm font-medium">{wo.title}</p>
                          <p className="text-xs capitalize text-muted-foreground">
                            {wo.maintenance_type.replace(/_/g, " ")}
                            {wo.estimated_minutes ? (
                              <span className="ml-2 inline-flex items-center gap-1">
                                <Clock className="h-3 w-3" />
                                {wo.estimated_minutes}m
                              </span>
                            ) : null}
                            {wo.final_cost ? (
                              <span className="ml-2">₹{wo.final_cost.toLocaleString("en-IN")}</span>
                            ) : null}
                          </p>

                          {completing === wo.id ? (
                            <div className="mt-2 space-y-1.5">
                              <div className="flex gap-1.5">
                                <Input type="number" min={0} placeholder="Minutes taken" value={minutes}
                                  onChange={(e) => setMinutes(e.target.value)} className="h-7 text-xs" />
                                <Input type="number" min={0} placeholder="Cost (₹)" value={cost}
                                  onChange={(e) => setCost(e.target.value)} className="h-7 text-xs" />
                              </div>
                              <div className="flex gap-1.5">
                                <Button size="sm" className="h-7 flex-1 text-xs" disabled={transition.isPending}
                                  onClick={() => submitComplete(wo.id)}>Confirm</Button>
                                <Button size="sm" variant="outline" className="h-7 text-xs"
                                  onClick={() => setCompleting(null)}>Cancel</Button>
                              </div>
                            </div>
                          ) : next ? (
                            <Button size="sm" variant="outline" className="mt-2 h-7 w-full gap-1 text-xs"
                              disabled={transition.isPending}
                              onClick={() => handleAdvance(wo, next)}>
                              {NEXT_LABEL[wo.status]}
                              <ArrowRight className={cn("h-3 w-3", transition.isPending && "animate-pulse")} />
                            </Button>
                          ) : null}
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

      {/* Assign engineer popup — shown when advancing approved → assigned */}
      <Modal open={!!assigning} onClose={() => setAssigning(null)} title="Assign work order">
        <div className="space-y-3">
          <p className="text-sm text-muted-foreground">
            Choose an engineer to assign this work order to.
          </p>
          {activeEngineers.length === 0 ? (
            <p className="text-sm text-muted-foreground">No active team members found.</p>
          ) : (
            <div className="space-y-1">
              {activeEngineers.map((u) => (
                <label key={u.id} className={cn(
                  "flex cursor-pointer items-center gap-3 rounded-lg border p-3 transition-colors hover:bg-accent/50",
                  assignedTo === u.id ? "border-primary bg-primary/5" : "border-border"
                )}>
                  <input type="radio" name="assign" value={u.id} checked={assignedTo === u.id}
                    onChange={() => setAssignedTo(u.id)} className="accent-primary" />
                  <span>
                    <span className="block text-sm font-medium">{u.full_name}</span>
                    <span className="block text-xs capitalize text-muted-foreground">{u.role}</span>
                  </span>
                </label>
              ))}
            </div>
          )}
          <div className="flex justify-end gap-2 pt-1">
            <Button variant="outline" size="sm" onClick={() => setAssigning(null)}>Cancel</Button>
            <Button size="sm" disabled={!assignedTo || transition.isPending}
              onClick={() => {
                if (assigning && assignedTo) {
                  assign.mutate({ id: assigning, assigned_to: assignedTo });
                  transition.mutate({ id: assigning, to_status: "assigned" });
                  setAssigning(null);
                }
              }}>
              Assign
            </Button>
          </div>
        </div>
      </Modal>
    </>
  );
}

function priority(p: string): "low" | "medium" | "high" {
  if (p === "critical" || p === "high") return "high";
  if (p === "low") return "low";
  return "medium";
}
