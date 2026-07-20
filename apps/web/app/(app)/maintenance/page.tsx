"use client";

import { AlertTriangle, ClipboardList, DollarSign, Plus, Timer } from "lucide-react";
import { useState, type FormEvent } from "react";

import { AgentConsole } from "@/components/agent-console";
import { KpiCard, Panel, Reveal } from "@/components/dashboard/primitives";
import { Sparkline, woSeries } from "@/components/dashboard/sparkline";
import { SkeletonCard } from "@/components/dashboard/states";
import { WorkOrderBoard } from "@/components/maintenance/work-order-board";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Modal } from "@/components/ui/modal";
import {
  useCreateWorkOrder,
  useMaintenanceAnalytics,
  useMyWorkOrders,
  useWorkOrders,
} from "@/lib/hooks/use-maintenance";
import { useAdminUsers } from "@/lib/hooks/use-settings";
import { hasPermission, usePermissions } from "@/lib/hooks/use-permissions";
import { dashboardRole, useAuthStore } from "@/lib/auth-store";
import type { Kpi } from "@/lib/mock/dashboard";

const KPI_ICONS = [ClipboardList, AlertTriangle, Timer, DollarSign];

const inr = (n: number) =>
  `₹${n.toLocaleString("en-IN")}`;

const selectCls =
  "h-10 w-full rounded-md border border-input bg-background px-3 text-sm capitalize outline-none focus:border-primary";

export default function MaintenancePage() {
  const user = useAuthStore((s) => s.user);
  const isEngineer = dashboardRole(user) === "engineer";
  const { data: allOrders, isLoading: allLoading } = useWorkOrders();
  const { data: myOrders, isLoading: myLoading } = useMyWorkOrders(
    isEngineer ? user?.id : undefined
  );
  const orders = isEngineer ? myOrders : allOrders;
  const isLoading = isEngineer ? myLoading : allLoading;
  const series = woSeries(orders?.items ?? []);
  const { data: analytics } = useMaintenanceAnalytics();
  const { data: perms } = usePermissions();
  const create = useCreateWorkOrder();
  const [open, setOpen] = useState(false);

  const kpis: Kpi[] = [
    { label: "Open Work Orders", value: `${analytics?.open_count ?? 0}`, hint: `${analytics?.total ?? 0} total` },
    {
      label: "Overdue Tasks",
      value: `${analytics?.overdue_count ?? 0}`,
      hint: "past due date",
      trend: analytics?.overdue_count ? "up" : undefined,
    },
    {
      label: "MTTR",
      value: analytics?.mttr_minutes != null ? `${analytics.mttr_minutes}` : "—",
      unit: "min",
      hint: "mean time to repair",
    },
    {
      label: "Maintenance Cost",
      value: analytics?.total_cost ? inr(analytics.total_cost) : "—",
      hint: "₹ from completed WOs",
    },
  ];

  return (
    <div className="space-y-6">
      <Reveal>
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Maintenance</h1>
            <p className="text-sm text-muted-foreground">
              Plan, execute, and track work orders across the plant.
            </p>
          </div>
          <Button className="gap-2" onClick={() => setOpen(true)}>
            <Plus className="h-4 w-4" />
            New Work Order
          </Button>
        </div>
      </Reveal>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {kpis.map((kpi, i) => (
          <Reveal key={kpi.label} delay={i * 0.05}>
            <KpiCard kpi={kpi} icon={KPI_ICONS[i]} />
          </Reveal>
        ))}
      </div>

      {/* MTTR + Maintenance Cost trend sparklines (from completed work orders) */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
        <Reveal>
          <Panel title="MTTR Trend">
            <Sparkline values={series.mttr} color="#10b981" />
            <p className="mt-1 text-xs text-muted-foreground">avg repair minutes per day</p>
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title="Maintenance Cost Trend">
            <Sparkline values={series.cost} color="#3b82f6" />
            <p className="mt-1 text-xs text-muted-foreground">₹ recorded per day</p>
          </Panel>
        </Reveal>
      </div>

      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <SkeletonCard key={i} rows={3} />
          ))}
        </div>
      ) : (
        <WorkOrderBoard workOrders={orders?.items ?? []} />
      )}

      <Reveal>
        <div className="rounded-xl border border-border bg-card p-5">
          <AgentConsole
            title="Ask KIRA — Maintenance"
            description="Predict failures, recommend actions, and summarize maintenance history."
            placeholder="e.g. What are the common failure modes for pump P-101?"
          />
        </div>
      </Reveal>

      {open && (
        <CreateWorkOrderModal
          canAssign={hasPermission(perms?.permissions, "users.read")}
          onClose={() => setOpen(false)}
          onCreate={async (body) => {
            await create.mutateAsync(body);
            setOpen(false);
          }}
          isPending={create.isPending}
        />
      )}
    </div>
  );
}

function CreateWorkOrderModal({
  canAssign,
  onClose,
  onCreate,
  isPending,
}: {
  canAssign: boolean;
  onClose: () => void;
  onCreate: (body: {
    title: string;
    maintenance_type?: string;
    priority?: string;
    due_date?: string;
    description?: string;
  }) => void;
  isPending: boolean;
}) {
  const [form, setForm] = useState({
    title: "",
    maintenance_type: "corrective",
    priority: "medium",
    due_date: "",
    description: "",
  });

  const set = (k: keyof typeof form) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement | HTMLTextAreaElement>) =>
      setForm((f) => ({ ...f, [k]: e.target.value }));

  function onSubmit(e: FormEvent) {
    e.preventDefault();
    const body: {
      title: string;
      maintenance_type?: string;
      priority?: string;
      due_date?: string;
      description?: string;
    } = {
      title: form.title,
      maintenance_type: form.maintenance_type,
      priority: form.priority,
    };
    if (form.description) body.description = form.description;
    if (form.due_date) body.due_date = new Date(form.due_date).toISOString();
    onCreate(body);
  }

  return (
    <Modal open onClose={onClose} title="New Work Order">
      <form onSubmit={onSubmit} className="space-y-3">
        <div>
          <label className="mb-1 block text-xs text-muted-foreground">Title *</label>
          <Input required value={form.title} onChange={set("title")} placeholder="Replace pump seal" />
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div>
            <label className="mb-1 block text-xs text-muted-foreground">Type</label>
            <select value={form.maintenance_type} onChange={set("maintenance_type")} className={selectCls}>
              <option value="corrective">Corrective</option>
              <option value="preventive">Preventive</option>
              <option value="predictive">Predictive</option>
              <option value="inspection">Inspection</option>
              <option value="emergency">Emergency</option>
            </select>
          </div>
          <div>
            <label className="mb-1 block text-xs text-muted-foreground">Priority</label>
            <select value={form.priority} onChange={set("priority")} className={selectCls}>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>
        </div>

        <div>
          <label className="mb-1 block text-xs text-muted-foreground">Due date</label>
          <Input type="date" value={form.due_date} onChange={set("due_date")} />
        </div>

        <div>
          <label className="mb-1 block text-xs text-muted-foreground">Description</label>
          <textarea
            value={form.description}
            onChange={set("description")}
            placeholder="Optional details…"
            rows={2}
            className="w-full rounded-md border border-input bg-background px-3 py-2 text-sm outline-none focus:border-primary resize-none"
          />
        </div>

        <div className="flex justify-end gap-2 pt-1">
          <Button type="button" variant="outline" size="sm" onClick={onClose}>Cancel</Button>
          <Button type="submit" size="sm" disabled={isPending}>
            {isPending ? "Creating…" : "Create work order"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
