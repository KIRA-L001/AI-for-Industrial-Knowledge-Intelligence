"use client";

import {
  Activity as ActivityIcon,
  Boxes,
  FileDown,
  FileText,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Modal } from "@/components/ui/modal";
import { useAuthStore } from "@/lib/auth-store";
import { relTime, layoutGraph, toDocItem } from "@/lib/dashboard-adapt";
import { useAnalytics, useAnalyticsDashboard, type Insight } from "@/lib/hooks/use-analytics";
import { useDocuments } from "@/lib/hooks/use-documents";
import { useGraph } from "@/lib/hooks/use-graph";
import { useMaintenanceAnalytics, useWorkOrders, type WorkOrder } from "@/lib/hooks/use-maintenance";
import { useDownloadReport } from "@/lib/hooks/use-reports";
import type { Kpi } from "@/lib/mock/dashboard";
import { DonutChart } from "./charts";
import { GraphPreview } from "./graph-preview";
import { Badge, KpiCard, Panel, Reveal } from "./primitives";
import { Sparkline, woSeries } from "./sparkline";
import { SkeletonCard } from "./states";
import { ActivityRow, DocumentRow, InsightRow, MaintenanceRow } from "./widgets";

const KPI_ICONS = [ActivityIcon, Boxes, Sparkles, ShieldCheck];

const sum = (d: Record<string, number>) => Object.values(d).reduce((a, b) => a + b, 0);
const pct = (n: number, total: number) => (total ? Math.round((n / total) * 100) : 0);
const inr = (n: number) => `₹${n.toLocaleString("en-IN")}`;

/** Map backend insight severity to the widget's icon kinds. */
const KIND_BY_SEVERITY = { critical: "risk", warning: "anomaly", info: "predictive" } as const;

const WO_OPEN = new Set([
  "draft", "pending_approval", "approved", "assigned", "scheduled",
  "in_progress", "waiting_parts", "waiting_approval",
]);

function toInsightRow(i: Insight, idx: number) {
  return {
    id: `${idx}`,
    kind: KIND_BY_SEVERITY[i.severity],
    title: i.text,
    detail: i.category,
    confidence: 0,
    at: "",
  };
}

/** Flatten work-order events into a newest-first activity feed. */
function toActivity(orders: WorkOrder[]) {
  return orders
    .flatMap((wo) =>
      wo.events.map((e) => ({
        id: e.id,
        actor: wo.code,
        action: e.kind.replace(/_/g, " "),
        target: e.to_status ? `→ ${e.to_status.replace(/_/g, " ")} · ${wo.title}` : wo.title,
        at: relTime(e.created_at),
        sort: e.created_at,
      })),
    )
    .sort((a, b) => b.sort.localeCompare(a.sort));
}

/** Open work orders with due dates, soonest first. */
function toUpcoming(orders: WorkOrder[]) {
  return orders
    .filter((wo) => WO_OPEN.has(wo.status) && wo.due_date)
    .sort((a, b) => a.due_date!.localeCompare(b.due_date!))
    .map((wo) => ({
      id: wo.id,
      equipment: `${wo.code} · ${wo.title}`,
      kind: wo.maintenance_type.replace(/_/g, " "),
      engineer: "",
      due: new Date(wo.due_date!).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" }),
      priority: (wo.priority === "critical" || wo.priority === "high" ? "high" : wo.priority === "low" ? "low" : "medium") as "high" | "medium" | "low",
    }));
}

export function LeadDashboard() {
  const router = useRouter();
  const user = useAuthStore((s) => s.user);
  const { data: analytics, isLoading } = useAnalytics();
  const { data: dash } = useAnalyticsDashboard();
  const { data: maint } = useMaintenanceAnalytics();
  const { data: orders } = useWorkOrders();
  const { data: docs } = useDocuments();
  const { data: graph } = useGraph();
  const download = useDownloadReport();
  const [modal, setModal] = useState<"insights" | "activity" | "calendar" | null>(null);
  const [downloading, setDownloading] = useState(false);

  // Real KPIs derived from the analytics distributions.
  const eqStatus = analytics?.equipment_status ?? {};
  const docStatus = analytics?.document_status ?? {};
  const eqTotal = sum(eqStatus);
  const operational = eqStatus.operational ?? 0;
  const critical = (eqStatus.offline ?? 0) + (eqStatus.decommissioned ?? 0);
  const warning = eqTotal - operational - critical;
  const docsReady = pct(docStatus.ready ?? 0, sum(docStatus));

  const kpis: Kpi[] = [
    { label: "Plant Health Score", value: `${pct(operational, eqTotal)}`, unit: "/100", hint: "operational share" },
    { label: "Total Equipment", value: `${eqTotal}`, hint: `${analytics?.kpis.projects ?? 0} projects` },
    { label: "Critical Assets", value: `${critical}`, hint: "offline / decommissioned", trend: critical ? "up" : undefined },
    { label: "Docs Ready", value: `${docsReady}`, unit: "%", hint: `${analytics?.kpis.documents ?? 0} documents` },
  ];

  const donut = [
    { name: "Operational", value: operational, color: "#10b981" },
    { name: "Warning", value: warning, color: "#f59e0b" },
    { name: "Critical", value: critical, color: "#ef4444" },
  ];
  const graphLayout = graph ? layoutGraph(graph) : { nodes: [], edges: [] as [string, string][] };
  const recentDocs = (docs?.items ?? []).slice(0, 3).map((d) => toDocItem(d));

  const insights = (dash?.insights ?? []).map(toInsightRow);
  const activity = toActivity(orders?.items ?? []);
  const upcoming = toUpcoming(orders?.items ?? []);

  // MTD tiles — all from user-recorded work-order data (cost, minutes).
  const downtimeHrs = maint ? (maint.downtime_minutes / 60).toFixed(1) : "—";
  const mttrHrs = maint?.mttr_minutes != null ? (maint.mttr_minutes / 60).toFixed(1) : "—";
  const series = woSeries(orders?.items ?? []);
  const tiles = [
    { title: "Maintenance Cost (MTD)", value: maint ? inr(maint.total_cost) : "—", hint: "recorded on completed work orders", spark: series.cost, color: "#3b82f6" },
    { title: "Downtime (MTD)", value: `${downtimeHrs} hrs`, hint: "repair time logged by engineers", spark: series.downtime, color: "#f59e0b" },
    { title: "MTTR (MTD)", value: `${mttrHrs} hrs`, hint: "mean time to repair", spark: series.mttr, color: "#10b981" },
  ];

  const firstName = (user?.full_name ?? "there").split(" ")[0];
  const greeting = new Date().getHours() < 12 ? "Good morning" : new Date().getHours() < 17 ? "Good afternoon" : "Good evening";

  const generateReport = async () => {
    setDownloading(true);
    try {
      await download("executive");
    } finally {
      setDownloading(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Hero */}
      <Reveal>
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">
              {greeting}, {firstName}! <span className="align-middle">👋</span>
            </h1>
            <p className="text-sm text-muted-foreground">
              {eqTotal} assets · {critical} critical · {analytics?.kpis.documents ?? 0} documents across the plant today.
            </p>
          </div>
          <Button className="gap-2" disabled={downloading} onClick={generateReport}>
            <FileDown className="h-4 w-4" />
            {downloading ? "Generating…" : "Generate Report"}
          </Button>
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

      {/* Equipment status + AI insights (live, rule-based) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Reveal>
          <Panel title="Equipment Status">
            <div className="grid grid-cols-1 items-center gap-4 sm:grid-cols-2">
              <DonutChart data={donut} total={eqTotal} centerLabel="Total Equipment" />
              <ul className="space-y-3">
                {donut.map((d) => (
                  <li key={d.name} className="flex items-center justify-between text-sm">
                    <span className="flex items-center gap-2">
                      <span className="h-2.5 w-2.5 rounded-full" style={{ background: d.color }} />
                      {d.name}
                    </span>
                    <span className="text-muted-foreground">
                      {d.value} ({pct(d.value, eqTotal)}%)
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title="AI Insights" action="View all insights" onAction={() => setModal("insights")}>
            <div className="space-y-4">
              {insights.length ? (
                insights.slice(0, 3).map((i) => <InsightRow key={i.id} insight={i} />)
              ) : (
                <p className="py-6 text-center text-sm text-muted-foreground">
                  No insights yet — all systems within thresholds.
                </p>
              )}
            </div>
          </Panel>
        </Reveal>
      </div>

      {/* Team activity + upcoming maintenance (live from work orders) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Reveal>
          <Panel title="Team Activity" action="View all activity" onAction={() => setModal("activity")}>
            <div className="space-y-4">
              {activity.length ? (
                activity.slice(0, 4).map((a) => <ActivityRow key={a.id} item={a} />)
              ) : (
                <p className="py-6 text-center text-sm text-muted-foreground">
                  No activity yet — create a work order to get started.
                </p>
              )}
            </div>
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title="Upcoming Maintenance" action="View calendar" onAction={() => setModal("calendar")}>
            <div className="space-y-1">
              {upcoming.length ? (
                upcoming.slice(0, 3).map((m) => <MaintenanceRow key={m.id} item={m} showEngineer={false} />)
              ) : (
                <p className="py-6 text-center text-sm text-muted-foreground">
                  Nothing scheduled — work orders with due dates appear here.
                </p>
              )}
            </div>
          </Panel>
        </Reveal>
      </div>

      {/* MTD tiles (live from user-recorded work-order data) */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {tiles.map((t, i) => (
          <Reveal key={t.title} delay={i * 0.05}>
            <Panel title={t.title}>
              <span className="text-2xl font-semibold">{t.value}</span>
              <div className="mt-2">
                <Sparkline values={t.spark} color={t.color} />
              </div>
              <p className="mt-1 text-xs text-muted-foreground">{t.hint}</p>
            </Panel>
          </Reveal>
        ))}
      </div>

      {/* Recent documents + knowledge graph (real) */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Reveal>
          <Panel title="Recent Documents" action="View all documents" onAction={() => router.push("/documents")}>
            {recentDocs.length ? (
              <div className="space-y-1">
                {recentDocs.map((d) => (
                  <DocumentRow key={d.id} doc={d} />
                ))}
              </div>
            ) : (
              <EmptyDocs />
            )}
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title="Knowledge Graph Overview" action="View full knowledge graph" onAction={() => router.push("/graph")}>
            <GraphPreview nodes={graphLayout.nodes} edges={graphLayout.edges} />
          </Panel>
        </Reveal>
      </div>

      {/* Popups */}
      <Modal open={modal === "insights"} onClose={() => setModal(null)} title="All AI Insights">
        <div className="space-y-4">
          {insights.length ? (
            insights.map((i) => <InsightRow key={i.id} insight={i} />)
          ) : (
            <p className="py-4 text-center text-sm text-muted-foreground">No insights yet.</p>
          )}
        </div>
      </Modal>

      <Modal open={modal === "activity"} onClose={() => setModal(null)} title="All Team Activity">
        <div className="space-y-4">
          {activity.length ? (
            activity.map((a) => <ActivityRow key={a.id} item={a} />)
          ) : (
            <p className="py-4 text-center text-sm text-muted-foreground">No activity yet.</p>
          )}
        </div>
      </Modal>

      <Modal open={modal === "calendar"} onClose={() => setModal(null)} title="Maintenance Calendar">
        {upcoming.length ? (
          <div className="space-y-4">
            {[...new Set(upcoming.map((m) => m.due))].map((date) => (
              <div key={date}>
                <div className="mb-2 flex items-center gap-2">
                  <Badge className="bg-primary/10 text-primary ring-primary/20">{date}</Badge>
                </div>
                <div className="space-y-1">
                  {upcoming
                    .filter((m) => m.due === date)
                    .map((m) => (
                      <MaintenanceRow key={m.id} item={m} showEngineer={false} />
                    ))}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="py-4 text-center text-sm text-muted-foreground">Nothing scheduled.</p>
        )}
      </Modal>
    </div>
  );
}

function EmptyDocs() {
  return (
    <div className="flex flex-col items-center gap-2 py-8 text-center">
      <FileText className="h-5 w-5 text-muted-foreground" />
      <p className="text-sm text-muted-foreground">No documents yet.</p>
    </div>
  );
}
