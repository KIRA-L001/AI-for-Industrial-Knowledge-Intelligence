"use client";

import { Gauge, PlayCircle, ShieldAlert, ShieldCheck, TrendingUp } from "lucide-react";

import { AgentConsole } from "@/components/agent-console";
import { ViolationBoard } from "@/components/compliance/violation-board";
import { KpiCard, Panel, Reveal } from "@/components/dashboard/primitives";
import { SkeletonCard } from "@/components/dashboard/states";
import { Button } from "@/components/ui/button";
import {
  useComplianceAnalytics,
  useEvaluateCompliance,
  useViolations,
} from "@/lib/hooks/use-compliance";
import type { Kpi } from "@/lib/mock/dashboard";

const KPI_ICONS = [Gauge, ShieldAlert, TrendingUp, ShieldCheck];

export default function CompliancePage() {
  const { data: violations, isLoading } = useViolations();
  const { data: analytics } = useComplianceAnalytics();
  const evaluate = useEvaluateCompliance();

  const critical = analytics?.by_severity?.critical ?? 0;
  const kpis: Kpi[] = [
    {
      label: "Compliance Score",
      value: `${analytics?.score ?? "—"}`,
      unit: "/100",
      hint: `${analytics?.total_violations ?? 0} total violations`,
    },
    {
      label: "Active Violations",
      value: `${analytics?.open_count ?? 0}`,
      hint: critical ? `${critical} critical` : "open",
      trend: analytics?.open_count ? "up" : undefined,
    },
    {
      label: "High-Risk Equipment",
      value: `${analytics?.high_risk_equipment?.length ?? 0}`,
      hint: "with open violations",
    },
    {
      label: "Standards Covered",
      value: `${Object.keys(analytics?.by_standard ?? {}).length}`,
      hint: "with open findings",
    },
  ];

  return (
    <div className="space-y-6">
      <Reveal>
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Compliance</h1>
            <p className="text-sm text-muted-foreground">
              Monitor regulatory compliance, detect violations, and track remediation.
            </p>
          </div>
          <Button
            className="gap-2"
            disabled={evaluate.isPending}
            onClick={() => evaluate.mutate()}
          >
            <PlayCircle className="h-4 w-4" />
            Run Evaluation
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

      {analytics?.ai_summary && (
        <Reveal>
          <Panel title="AI Compliance Summary">
            <p className="text-sm text-muted-foreground">{analytics.ai_summary}</p>
            {Object.keys(analytics.by_standard).length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {Object.entries(analytics.by_standard).map(([std, n]) => (
                  <span
                    key={std}
                    className="rounded-full border border-border px-2.5 py-0.5 text-xs text-muted-foreground"
                  >
                    {std}: {n}
                  </span>
                ))}
              </div>
            )}
          </Panel>
        </Reveal>
      )}

      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <SkeletonCard key={i} rows={3} />
          ))}
        </div>
      ) : (
        <ViolationBoard violations={violations?.items ?? []} />
      )}

      <Reveal>
        <div className="rounded-xl border border-border bg-card p-5">
          <AgentConsole
            title="Ask KIRA — Compliance"
            description="Ask about equipment compliance, violations, standards, and audit readiness."
            placeholder="e.g. Is Pump P-101 compliant? Which inspections are overdue?"
          />
        </div>
      </Reveal>
    </div>
  );
}
