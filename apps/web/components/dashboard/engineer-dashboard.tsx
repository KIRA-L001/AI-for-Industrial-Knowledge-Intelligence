"use client";

import {
  AlertTriangle,
  Boxes,
  CalendarClock,
  ClipboardList,
  FileText,
} from "lucide-react";

import { useAuthStore } from "@/lib/auth-store";
import { layoutGraph, toDocItem, toEquipmentItem } from "@/lib/dashboard-adapt";
import { useAnalyticsDashboard } from "@/lib/hooks/use-analytics";
import { useEquipment, useProjects } from "@/lib/hooks/use-catalog";
import { useDocuments } from "@/lib/hooks/use-documents";
import { useGraph } from "@/lib/hooks/use-graph";
import { useWorkOrders, type WorkOrder } from "@/lib/hooks/use-maintenance";
import type { Kpi, Priority, TaskStatus } from "@/lib/mock/dashboard";
import { GraphPreview } from "./graph-preview";
import { KpiCard, Panel, Reveal } from "./primitives";
import { EmptyState, SkeletonCard } from "./states";
import {
  AiRecommendation,
  DocumentRow,
  EquipmentCard,
  EquipmentRow,
  HealthRow,
  MaintenanceRow,
  ScheduleTimeline,
  TaskRow,
} from "./widgets";

const KPI_ICONS = [ClipboardList, Boxes, CalendarClock, AlertTriangle];

const WO_OPEN = new Set([
  "draft", "pending_approval", "approved", "assigned", "scheduled",
  "in_progress", "waiting_parts", "waiting_approval",
]);

const priority = (p: string): Priority =>
  p === "critical" || p === "high" ? "high" : p === "low" ? "low" : "medium";

function toTask(wo: WorkOrder) {
  return {
    id: wo.id,
    title: wo.title,
    kind: wo.maintenance_type.replace(/_/g, " "),
    priority: priority(wo.priority),
    status: (wo.status === "in_progress" ? "in_progress" : "todo") as TaskStatus,
    due: wo.due_date ? new Date(wo.due_date).toLocaleDateString() : "—",
    equipment: wo.code,
  };
}

export function EngineerDashboard() {
  const user = useAuthStore((s) => s.user);
  const { data: eq, isLoading } = useEquipment();
  const { data: docs } = useDocuments();
  const { data: graph } = useGraph();
  const { data: orders } = useWorkOrders();
  const { data: dash } = useAnalyticsDashboard();
  const { data: projects } = useProjects();

  // Projects this engineer is assigned to.
  const myProjects = (projects?.items ?? []).filter((p) => user?.id && p.member_ids.includes(user.id));

  const equipment = (eq?.items ?? []).map(toEquipmentItem);
  const alerts = equipment.filter((e) => e.status !== "operational").length;
  const recentDocs = (docs?.items ?? []).slice(0, 3).map((d) => toDocItem(d));
  const graphLayout = graph ? layoutGraph(graph, 6) : { nodes: [], edges: [] as [string, string][] };

  // My open work orders (fall back to all open when nothing is assigned to me).
  const all = orders?.items ?? [];
  const open = all.filter((wo) => WO_OPEN.has(wo.status));
  const mine = open.filter((wo) => wo.assigned_to === user?.id);
  const tasks = (mine.length ? mine : open).map(toTask);

  const today = new Date().toDateString();
  const schedule = open
    .filter((wo) => wo.due_date && new Date(wo.due_date).toDateString() === today)
    .map((wo) => ({
      id: wo.id,
      time: new Date(wo.due_date!).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      title: wo.title,
      kind: wo.maintenance_type.replace(/_/g, " "),
    }));

  const history = all
    .filter((wo) => wo.status === "completed" || wo.status === "closed")
    .slice(0, 3)
    .map((wo) => ({
      id: wo.id,
      equipment: `${wo.code} · ${wo.title}`,
      kind: wo.maintenance_type.replace(/_/g, " "),
      engineer: "",
      due: new Date(wo.created_at).toLocaleDateString(),
      priority: priority(wo.priority),
    }));

  // First live insight doubles as the AI recommendation.
  const top = dash?.insights?.[0];
  const recommendation = top
    ? {
        id: "top",
        kind: (top.severity === "critical" ? "risk" : top.severity === "warning" ? "anomaly" : "predictive") as "risk" | "anomaly" | "predictive",
        title: top.text,
        detail: `Category: ${top.category}`,
        confidence: 0,
        at: "",
      }
    : null;

  const kpis: Kpi[] = [
    { label: "My Tasks", value: `${tasks.length}`, hint: "open work orders" },
    { label: "Assigned Equipment", value: `${equipment.length}`, hint: "Total equipment" },
    { label: "Today's Maintenance", value: `${schedule.length}`, hint: "due today" },
    { label: "Active Alerts", value: `${alerts}`, hint: "Require attention", trend: alerts ? "up" : undefined },
  ];

  const firstName = (user?.full_name ?? "there").split(" ")[0];
  const greeting = new Date().getHours() < 12 ? "Good morning" : new Date().getHours() < 17 ? "Good afternoon" : "Good evening";

  return (
    <div className="space-y-6">
      {/* Hero */}
      <Reveal>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            {greeting}, {firstName}! <span className="align-middle">👋</span>
          </h1>
          <p className="text-sm text-muted-foreground">
            {tasks.length} open work orders · {equipment.length} assets · {alerts} need attention.
          </p>
        </div>
      </Reveal>

      {/* KPIs */}
      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <SkeletonCard key={i} rows={1} />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {kpis.map((kpi, i) => (
            <Reveal key={kpi.label} delay={i * 0.05}>
              <KpiCard kpi={kpi} icon={KPI_ICONS[i]} />
            </Reveal>
          ))}
        </div>
      )}

      {/* Tasks + assigned equipment (both live) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Reveal>
          <Panel title="My Tasks">
            {tasks.length ? (
              <div className="space-y-1">
                {tasks.slice(0, 5).map((t) => (
                  <TaskRow key={t.id} task={t} />
                ))}
              </div>
            ) : (
              <EmptyState icon={ClipboardList} title="No open work orders" />
            )}
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title="Assigned Equipment">
            {equipment.length ? (
              <div className="space-y-1">
                {equipment.slice(0, 5).map((e) => (
                  <EquipmentRow key={e.id} item={e} />
                ))}
              </div>
            ) : (
              <EmptyState icon={Boxes} title="No equipment assigned" />
            )}
          </Panel>
        </Reveal>
      </div>

      {/* My assigned projects */}
      {myProjects.length > 0 && (
        <Reveal>
          <Panel title="My Projects">
            <div className="space-y-2">
              {myProjects.map((p) => (
                <div key={p.id} className="flex items-center justify-between rounded-lg border border-border px-3 py-2 text-sm">
                  <span className="font-medium">{p.name}</span>
                  <span className="rounded-full border border-border px-2 py-0.5 text-xs capitalize text-muted-foreground">
                    {p.status.replace(/_/g, " ")}
                  </span>
                </div>
              ))}
            </div>
          </Panel>
        </Reveal>
      )}

      {/* Today's schedule + AI recommendation (both live) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Reveal>
          <Panel title="Today's Schedule">
            {schedule.length ? (
              <ScheduleTimeline items={schedule} />
            ) : (
              <EmptyState icon={CalendarClock} title="Nothing due today" />
            )}
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title="AI Recommendation">
            {recommendation ? (
              <AiRecommendation insight={recommendation} />
            ) : (
              <EmptyState icon={AlertTriangle} title="No recommendations — all clear" />
            )}
          </Panel>
        </Reveal>
      </div>

      {/* Equipment cards (real) */}
      {equipment.length > 0 && (
        <Reveal>
          <Panel title="Assigned Equipment Details">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {equipment.slice(0, 4).map((e) => (
                <EquipmentCard key={e.id} item={e} />
              ))}
            </div>
          </Panel>
        </Reveal>
      )}

      {/* Documents + health + history (all live) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Reveal>
          <Panel title="Recent Documents">
            {recentDocs.length ? (
              <div className="space-y-1">
                {recentDocs.map((d) => (
                  <DocumentRow key={d.id} doc={d} />
                ))}
              </div>
            ) : (
              <EmptyState icon={FileText} title="No documents yet" />
            )}
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title="Equipment Health">
            {equipment.length ? (
              <div className="space-y-4 pt-1">
                {equipment.slice(0, 5).map((e) => (
                  <HealthRow key={e.id} item={e} />
                ))}
              </div>
            ) : (
              <EmptyState icon={Boxes} title="No equipment" />
            )}
          </Panel>
        </Reveal>
        <Reveal delay={0.1}>
          <Panel title="Maintenance History">
            {history.length ? (
              <div className="space-y-1">
                {history.map((m) => (
                  <MaintenanceRow key={m.id} item={m} showEngineer={false} />
                ))}
              </div>
            ) : (
              <EmptyState icon={ClipboardList} title="No completed work yet" />
            )}
          </Panel>
        </Reveal>
      </div>

      {/* Knowledge graph (real, scoped preview) */}
      <Reveal>
        <Panel title="Knowledge Graph (My Scope)">
          <GraphPreview nodes={graphLayout.nodes} edges={graphLayout.edges} />
        </Panel>
      </Reveal>
    </div>
  );
}
