"use client";

import type { LucideIcon } from "lucide-react";
import {
  Activity,
  AlertTriangle,
  Bot,
  Clock,
  FileText,
  Sparkles,
  TrendingUp,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type {
  ActivityItem,
  DocItem,
  EquipmentItem,
  Insight,
  MaintenanceItem,
  ScheduleItem,
  Task,
} from "@/lib/mock/dashboard";
import { HealthBar, PriorityBadge, StatusBadge } from "./primitives";

/** Task list row. */
export function TaskRow({ task }: { task: Task }) {
  return (
    <div className="flex items-center justify-between gap-3 rounded-lg px-2 py-2 transition-colors hover:bg-accent">
      <div className="min-w-0">
        <p className="truncate text-sm font-medium">{task.title}</p>
        <p className="truncate text-xs text-muted-foreground">{task.kind}</p>
      </div>
      <PriorityBadge priority={task.priority} />
    </div>
  );
}

/** Assigned equipment row with status. */
export function EquipmentRow({ item }: { item: EquipmentItem }) {
  return (
    <div className="flex items-center justify-between gap-3 rounded-lg px-2 py-2 transition-colors hover:bg-accent">
      <div className="min-w-0">
        <p className="truncate text-sm font-medium">{item.name}</p>
        <p className="truncate text-xs text-muted-foreground">{item.type}</p>
      </div>
      <StatusBadge status={item.status} />
    </div>
  );
}

/** Full equipment card with health + maintenance dates. */
export function EquipmentCard({ item }: { item: EquipmentItem }) {
  return (
    <div className="rounded-lg border border-border p-3 transition-colors hover:bg-accent/50">
      <div className="flex items-center justify-between">
        <p className="text-sm font-medium">{item.name}</p>
        <StatusBadge status={item.status} />
      </div>
      <p className="text-xs text-muted-foreground">{item.type}</p>
      <div className="mt-3 flex items-center gap-2">
        <HealthBar value={item.health} />
        <span className="w-9 shrink-0 text-right text-xs font-medium">{item.health}%</span>
      </div>
      <div className="mt-3 flex justify-between text-[11px] text-muted-foreground">
        <span>Last: {item.lastMaintenance}</span>
        <span>Next: {item.nextMaintenance}</span>
      </div>
    </div>
  );
}

/** Health bar row (name + bar + %). */
export function HealthRow({ item }: { item: EquipmentItem }) {
  return (
    <div className="flex items-center gap-3">
      <span className="w-28 shrink-0 truncate text-xs">{item.name}</span>
      <HealthBar value={item.health} />
      <span className="w-9 shrink-0 text-right text-xs font-medium">{item.health}%</span>
    </div>
  );
}

/** Maintenance / history row. `showEngineer` toggles the assignee line. */
export function MaintenanceRow({ item, showEngineer = true }: { item: MaintenanceItem; showEngineer?: boolean }) {
  return (
    <div className="flex items-center justify-between gap-3 rounded-lg px-2 py-2 transition-colors hover:bg-accent">
      <div className="min-w-0">
        <p className="truncate text-sm font-medium">{item.equipment}</p>
        <p className="truncate text-xs text-muted-foreground">
          {item.kind}
          {showEngineer && ` · ${item.engineer}`}
        </p>
      </div>
      <div className="flex shrink-0 items-center gap-2">
        <span className="text-xs text-muted-foreground">{item.due}</span>
        <PriorityBadge priority={item.priority} />
      </div>
    </div>
  );
}

/** Document row. */
export function DocumentRow({ doc }: { doc: DocItem }) {
  return (
    <div className="flex items-center gap-3 rounded-lg px-2 py-2 transition-colors hover:bg-accent">
      <div className="rounded-md bg-destructive/10 p-1.5">
        <FileText className="h-4 w-4 text-destructive" />
      </div>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm font-medium">{doc.name}</p>
        <p className="text-xs text-muted-foreground">
          {doc.type} · {doc.updated}
        </p>
      </div>
    </div>
  );
}

const initials = (name: string) =>
  name.split(" ").map((w) => w[0]).slice(0, 2).join("");

/** Activity feed row. */
export function ActivityRow({ item }: { item: ActivityItem }) {
  return (
    <div className="flex items-center gap-3">
      <div className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-primary/10 text-xs font-medium text-primary">
        {initials(item.actor)}
      </div>
      <div className="min-w-0 flex-1">
        <p className="truncate text-sm">
          <span className="font-medium">{item.actor}</span>{" "}
          <span className="text-muted-foreground">
            {item.action} {item.target}
          </span>
        </p>
      </div>
      <span className="shrink-0 text-xs text-muted-foreground">{item.at}</span>
    </div>
  );
}

const INSIGHT_ICON: Record<Insight["kind"], LucideIcon> = {
  anomaly: Activity,
  predictive: TrendingUp,
  risk: AlertTriangle,
};

/** AI insight row (Lead insights list). */
export function InsightRow({ insight }: { insight: Insight }) {
  const Icon = INSIGHT_ICON[insight.kind];
  return (
    <div className="flex items-start gap-3">
      <div className="mt-0.5 rounded-md bg-primary/10 p-1.5">
        <Icon className="h-4 w-4 text-primary" />
      </div>
      <div className="min-w-0 flex-1">
        <p className="text-sm font-medium leading-snug">{insight.title}</p>
        <p className="text-xs text-muted-foreground">{insight.detail}</p>
      </div>
      <span className="shrink-0 text-xs text-muted-foreground">{insight.at}</span>
    </div>
  );
}

/** Featured AI recommendation card (Engineer). */
export function AiRecommendation({ insight }: { insight: Insight }) {
  return (
    <div className="relative overflow-hidden rounded-lg border border-primary/20 bg-gradient-to-br from-primary/5 to-transparent p-4">
      <div className="flex items-start gap-3">
        <div className="rounded-lg bg-primary/10 p-2">
          <Bot className="h-5 w-5 text-primary" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-sm font-medium">{insight.title}</p>
          <p className="mt-1 text-xs text-muted-foreground">{insight.detail}</p>
          <div className="mt-3 flex items-center gap-3">
            <Button size="sm">View Details</Button>
            <span className="inline-flex items-center gap-1 text-xs text-muted-foreground">
              <Sparkles className="h-3 w-3" />
              {insight.confidence}% confidence
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}

/** Today's schedule timeline. */
export function ScheduleTimeline({ items }: { items: ScheduleItem[] }) {
  return (
    <ol className="relative space-y-4 border-l border-border pl-5">
      {items.map((s) => (
        <li key={s.id} className="relative">
          <span className="absolute -left-[27px] top-1 grid h-4 w-4 place-items-center rounded-full border border-border bg-card">
            <Clock className="h-2.5 w-2.5 text-primary" />
          </span>
          <p className="text-xs font-medium text-primary">{s.time}</p>
          <p className="text-sm font-medium">{s.title}</p>
          <p className="text-xs text-muted-foreground">{s.kind}</p>
        </li>
      ))}
    </ol>
  );
}

/** Quick action buttons row. */
export function QuickActions({
  actions,
}: {
  actions: { label: string; icon: LucideIcon; onClick?: () => void }[];
}) {
  return (
    <div className="flex flex-wrap gap-2">
      {actions.map(({ label, icon: Icon, onClick }) => (
        <Button key={label} variant="outline" size="sm" onClick={onClick} className={cn("gap-2")}>
          <Icon className="h-4 w-4" />
          {label}
        </Button>
      ))}
    </div>
  );
}
