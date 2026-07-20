"use client";

import {
  Activity,
  AlertTriangle,
  Bot,
  DollarSign,
  Download,
  Gauge,
  Lightbulb,
  Network,
  ShieldCheck,
  Wrench,
} from "lucide-react";
import { useState } from "react";

import { AgentConsole } from "@/components/agent-console";
import { DistributionChart } from "@/components/charts/distribution-chart";
import { DonutChart } from "@/components/charts/donut-chart";
import { TrendChart } from "@/components/charts/trend-chart";
import { Badge, HealthBar, KpiCard, Panel, Reveal } from "@/components/dashboard/primitives";
import { SkeletonCard } from "@/components/dashboard/states";
import { Button } from "@/components/ui/button";
import { API_BASE_URL } from "@/lib/api";
import { useAuthStore } from "@/lib/auth-store";
import { useAnalyticsDashboard, type Insight } from "@/lib/hooks/use-analytics";
import type { Kpi } from "@/lib/mock/dashboard";
import { cn } from "@/lib/utils";

const TABS = ["Executive", "Equipment", "Maintenance", "Compliance", "AI", "Knowledge Graph"] as const;
type Tab = (typeof TABS)[number];

const INSIGHT_STYLE: Record<Insight["severity"], string> = {
  critical: "bg-destructive/10 text-destructive ring-destructive/20",
  warning: "bg-amber-500/10 text-amber-500 ring-amber-500/20",
  info: "bg-sky-500/10 text-sky-500 ring-sky-500/20",
};

export default function AnalyticsPage() {
  const { data, isLoading } = useAnalyticsDashboard();
  const [tab, setTab] = useState<Tab>("Executive");
  const token = useAuthStore((s) => s.accessToken);

  const exportCsv = async () => {
    const res = await fetch(`${API_BASE_URL}/analytics/export`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) return;
    const url = URL.createObjectURL(await res.blob());
    const a = document.createElement("a");
    a.href = url;
    a.download = "kira-analytics.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-6">
      <Reveal>
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Analytics</h1>
            <p className="text-sm text-muted-foreground">
              Plant performance across equipment, maintenance, compliance, AI, and knowledge.
            </p>
          </div>
          <Button variant="outline" className="gap-2" onClick={exportCsv}>
            <Download className="h-4 w-4" />
            Export CSV
          </Button>
        </div>
      </Reveal>

      <Reveal>
        <div className="flex flex-wrap gap-1 rounded-lg border border-border bg-card p-1">
          {TABS.map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={cn(
                "rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
                tab === t ? "bg-primary text-primary-foreground" : "text-muted-foreground hover:bg-accent",
              )}
            >
              {t}
            </button>
          ))}
        </div>
      </Reveal>

      {isLoading || !data ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <SkeletonCard key={i} rows={2} />
          ))}
        </div>
      ) : (
        <>
          {tab === "Executive" && <ExecutiveTab data={data} />}
          {tab === "Equipment" && <EquipmentTab data={data} />}
          {tab === "Maintenance" && <MaintenanceTab data={data} />}
          {tab === "Compliance" && <ComplianceTab data={data} />}
          {tab === "AI" && <AiTab data={data} />}
          {tab === "Knowledge Graph" && <GraphTab data={data} />}
        </>
      )}

      <Reveal>
        <div className="rounded-xl border border-border bg-card p-5">
          <AgentConsole
            title="Ask KIRA — Analytics"
            description="Natural-language questions over plant KPIs, trends, and metrics."
            placeholder="e.g. How many work orders are overdue? What's our compliance score?"
          />
        </div>
      </Reveal>
    </div>
  );
}

type Dash = NonNullable<ReturnType<typeof useAnalyticsDashboard>["data"]>;

function Kpis({ kpis, icons }: { kpis: Kpi[]; icons: (typeof Gauge)[] }) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {kpis.map((kpi, i) => (
        <Reveal key={kpi.label} delay={i * 0.05}>
          <KpiCard kpi={kpi} icon={icons[i]} />
        </Reveal>
      ))}
    </div>
  );
}

function pct(v: number | null): string {
  return v == null ? "—" : `${Math.round(v * 100)}%`;
}

function ExecutiveTab({ data }: { data: Dash }) {
  const ex = data.executive;
  const kpis: Kpi[] = [
    { label: "Plant Health", value: `${ex.plant_health ?? "—"}`, unit: "/100", hint: "availability + compliance + completion" },
    { label: "Equipment Availability", value: pct(ex.equipment_availability), hint: `${data.equipment.total} assets` },
    { label: "Compliance Score", value: `${ex.compliance_score}`, unit: "/100", hint: `${data.compliance.open_count} open violations` },
    {
      label: "Active Alerts",
      value: `${ex.active_alerts}`,
      hint: "overdue WOs + open violations",
      trend: ex.active_alerts ? "up" : undefined,
    },
  ];
  return (
    <div className="space-y-4">
      <Kpis kpis={kpis} icons={[Gauge, Activity, ShieldCheck, AlertTriangle]} />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Reveal>
          <Panel title="Plant Health" icon={Gauge}>
            <div className="space-y-3">
              {[
                ["Availability", (ex.equipment_availability ?? 0) * 100],
                ["Compliance", ex.compliance_score],
                ["WO Completion", data.maintenance.completion_rate * 100],
                ...(ex.ai_health != null ? [["AI Health", ex.ai_health] as [string, number]] : []),
              ].map(([label, value]) => (
                <div key={label as string}>
                  <div className="mb-1 flex justify-between text-xs">
                    <span className="text-muted-foreground">{label}</span>
                    <span className="font-medium">{Math.round(value as number)}%</span>
                  </div>
                  <HealthBar value={value as number} />
                </div>
              ))}
            </div>
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title="Maintenance Cost" icon={DollarSign}>
            <p className="text-3xl font-semibold">₹{ex.maintenance_cost.toLocaleString("en-IN")}</p>
            <p className="mt-1 text-xs text-muted-foreground">
              {ex.open_work_orders} open · {ex.overdue_work_orders} overdue work orders
            </p>
          </Panel>
        </Reveal>
        <Reveal delay={0.1}>
          <InsightsPanel insights={data.insights} />
        </Reveal>
      </div>
    </div>
  );
}

function InsightsPanel({ insights }: { insights: Insight[] }) {
  return (
    <Panel title="AI Insights" icon={Lightbulb} className="h-full">
      {insights.length === 0 ? (
        <p className="py-4 text-center text-xs text-muted-foreground">No insights yet.</p>
      ) : (
        <ul className="space-y-2">
          {insights.map((ins, i) => (
            <li key={i} className="flex items-start gap-2 text-xs">
              <Badge className={INSIGHT_STYLE[ins.severity]}>{ins.severity}</Badge>
              <span className="text-muted-foreground">{ins.text}</span>
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function EquipmentTab({ data }: { data: Dash }) {
  const eq = data.equipment;
  const kpis: Kpi[] = [
    { label: "Total Assets", value: `${eq.total}` },
    { label: "Availability", value: pct(eq.availability), hint: "operational share" },
    { label: "Offline", value: `${eq.by_status.offline ?? 0}`, trend: eq.by_status.offline ? "up" : undefined },
    { label: "High-Risk", value: `${eq.high_risk.length}`, hint: "open compliance violations" },
  ];
  return (
    <div className="space-y-4">
      <Kpis kpis={kpis} icons={[Activity, Gauge, AlertTriangle, ShieldCheck]} />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Reveal>
          <Panel title="Health Distribution">
            <DonutChart data={eq.by_status} />
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title="Criticality">
            <DistributionChart data={eq.by_criticality} />
          </Panel>
        </Reveal>
      </div>
    </div>
  );
}

function MaintenanceTab({ data }: { data: Dash }) {
  const m = data.maintenance;
  const kpis: Kpi[] = [
    { label: "MTTR", value: m.mttr_minutes != null ? `${m.mttr_minutes}` : "—", unit: "min" },
    { label: "Completion Rate", value: pct(m.completion_rate) },
    { label: "Backlog", value: `${m.open_count}`, hint: `${m.overdue_count} overdue` },
    { label: "Total Cost", value: `₹${m.total_cost.toLocaleString("en-IN")}` },
  ];
  return (
    <div className="space-y-4">
      <Kpis kpis={kpis} icons={[Wrench, Gauge, AlertTriangle, DollarSign]} />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Reveal>
          <Panel title="Work Orders by Status">
            <DistributionChart data={m.by_status} />
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title="Preventive vs Corrective">
            <DonutChart data={m.by_type} />
          </Panel>
        </Reveal>
      </div>
    </div>
  );
}

function ComplianceTab({ data }: { data: Dash }) {
  const c = data.compliance;
  const kpis: Kpi[] = [
    { label: "Compliance Score", value: `${c.score}`, unit: "/100" },
    { label: "Active Violations", value: `${c.open_count}`, trend: c.open_count ? "up" : undefined },
    { label: "Critical", value: `${c.by_severity.critical ?? 0}` },
    { label: "Total Recorded", value: `${c.total_violations}` },
  ];
  return (
    <div className="space-y-4">
      <Kpis kpis={kpis} icons={[ShieldCheck, AlertTriangle, AlertTriangle, Activity]} />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Reveal>
          <Panel title="Violation Trend (per minute)">
            <TrendChart data={c.trend} />
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title="Risk Distribution">
            <DonutChart data={c.by_severity} />
          </Panel>
        </Reveal>
      </div>
      {c.ai_summary && (
        <Reveal>
          <Panel title="AI Compliance Summary" icon={Bot}>
            <p className="text-sm text-muted-foreground">{c.ai_summary}</p>
          </Panel>
        </Reveal>
      )}
    </div>
  );
}

function AiTab({ data }: { data: Dash }) {
  const ai = data.ai;
  const kpis: Kpi[] = [
    { label: "Total Queries", value: `${ai.total_queries}`, hint: "since restart" },
    { label: "Citation Accuracy", value: pct(ai.citation_accuracy) },
    { label: "Grounding", value: pct(ai.grounding), hint: "hallucination proxy" },
    { label: "Avg Latency", value: ai.avg_latency_ms != null ? `${Math.round(ai.avg_latency_ms)}` : "—", unit: "ms" },
  ];
  return (
    <div className="space-y-4">
      <Kpis kpis={kpis} icons={[Bot, ShieldCheck, Gauge, Activity]} />
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Reveal>
          <Panel title="Agent Usage">
            <DistributionChart data={ai.agent_usage} />
          </Panel>
        </Reveal>
        <Reveal delay={0.05}>
          <Panel title="Quality Metrics">
            <div className="space-y-3 pt-1">
              {[
                ["Citation accuracy", ai.citation_accuracy],
                ["Grounding", ai.grounding],
                ["Context relevance", ai.context_relevance],
                ["Tool success", ai.tool_success_rate],
              ].map(([label, value]) => (
                <div key={label as string}>
                  <div className="mb-1 flex justify-between text-xs">
                    <span className="text-muted-foreground">{label}</span>
                    <span className="font-medium">{pct(value as number | null)}</span>
                  </div>
                  <HealthBar value={((value as number | null) ?? 0) * 100} />
                </div>
              ))}
            </div>
          </Panel>
        </Reveal>
      </div>
    </div>
  );
}

function GraphTab({ data }: { data: Dash }) {
  const g = data.graph;
  const kpis: Kpi[] = [
    { label: "Nodes", value: `${g.nodes}` },
    { label: "Relationships", value: `${g.edges}` },
    { label: "Graph Density", value: `${g.density}` },
    { label: "Entity Types", value: `${Object.keys(g.by_entity_type).length}` },
  ];
  return (
    <div className="space-y-4">
      <Kpis kpis={kpis} icons={[Network, Network, Gauge, Activity]} />
      <Reveal>
        <Panel title="Entities by Type">
          <DistributionChart data={g.by_entity_type} />
        </Panel>
      </Reveal>
    </div>
  );
}
