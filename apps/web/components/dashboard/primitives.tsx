"use client";

import { motion } from "framer-motion";
import type { LucideIcon } from "lucide-react";
import { ArrowRight, TrendingDown, TrendingUp } from "lucide-react";
import type { ReactNode } from "react";

import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import type { Kpi, Priority, Status } from "@/lib/mock/dashboard";

/** Fade+rise wrapper so widgets animate in on mount. */
export function Reveal({ children, delay = 0, className }: { children: ReactNode; delay?: number; className?: string }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay, ease: "easeOut" }}
      className={className}
    >
      {children}
    </motion.div>
  );
}

/** Section header with optional "view all" link on the right. */
export function SectionHeader({
  title,
  action,
  onAction,
}: {
  title: string;
  action?: string;
  onAction?: () => void;
}) {
  return (
    <div className="flex items-center justify-between">
      <h3 className="text-sm font-semibold tracking-tight">{title}</h3>
      {action && (
        <button
          onClick={onAction}
          className="inline-flex items-center gap-1 text-xs font-medium text-primary transition-colors hover:opacity-80"
        >
          {action}
          <ArrowRight className="h-3 w-3" />
        </button>
      )}
    </div>
  );
}

/** A titled panel — the workhorse container for every widget. */
export function Panel({
  title,
  action,
  onAction,
  icon: Icon,
  className,
  children,
}: {
  title?: string;
  action?: string;
  onAction?: () => void;
  icon?: LucideIcon;
  className?: string;
  children: ReactNode;
}) {
  return (
    <Card className={cn("flex flex-col p-5 transition-shadow duration-200 hover:shadow-card-md", className)}>
      {title && (
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            {Icon && <Icon className="h-4 w-4 text-primary" />}
            <h3 className="text-sm font-semibold tracking-tight">{title}</h3>
          </div>
          {action && (
            <button
              onClick={onAction}
              className="inline-flex items-center gap-1 text-xs font-medium text-primary transition-colors hover:opacity-80"
            >
              {action}
              <ArrowRight className="h-3 w-3" />
            </button>
          )}
        </div>
      )}
      {children}
    </Card>
  );
}

/** KPI stat card with trend delta. */
export function KpiCard({ kpi, icon: Icon }: { kpi: Kpi; icon?: LucideIcon }) {
  const Trend = kpi.trend === "down" ? TrendingDown : TrendingUp;
  return (
    <Card className="group relative overflow-hidden p-5 transition-all duration-200 hover:-translate-y-0.5 hover:shadow-card-md">
      {/* accent hairline that brightens on hover */}
      <span className="rule-accent absolute inset-x-0 top-0 h-0.5 opacity-0 transition-opacity duration-300 group-hover:opacity-100" />
      <div className="flex items-start justify-between">
        <span className="text-xs font-medium uppercase tracking-wide text-muted-foreground">{kpi.label}</span>
        {Icon && (
          <span className="rounded-md bg-primary/10 p-1.5 text-primary ring-1 ring-inset ring-primary/15">
            <Icon className="h-4 w-4" />
          </span>
        )}
      </div>
      <div className="mt-3 flex items-baseline gap-1" data-metric>
        <span className="text-3xl font-semibold tracking-tight tabular-nums">{kpi.value}</span>
        {kpi.unit && <span className="text-sm text-muted-foreground">{kpi.unit}</span>}
      </div>
      <div className="mt-2 flex items-center gap-1.5 text-xs">
        {kpi.delta && (
          <span
            className={cn(
              "inline-flex items-center gap-1 rounded-full px-1.5 py-0.5 font-medium",
              kpi.trend === "down"
                ? "bg-destructive/10 text-destructive"
                : "bg-success/10 text-success",
            )}
          >
            <Trend className="h-3 w-3" />
            {kpi.delta}
          </span>
        )}
        {kpi.hint && <span className="text-muted-foreground">{kpi.hint}</span>}
      </div>
    </Card>
  );
}

// ── status / priority badges ──────────────────────────────────
const STATUS_STYLE: Record<Status, string> = {
  operational: "bg-emerald-500/10 text-emerald-500 ring-emerald-500/20",
  warning: "bg-amber-500/10 text-amber-500 ring-amber-500/20",
  critical: "bg-destructive/10 text-destructive ring-destructive/20",
};
const PRIORITY_STYLE: Record<Priority, string> = {
  high: "bg-destructive/10 text-destructive ring-destructive/20",
  medium: "bg-amber-500/10 text-amber-500 ring-amber-500/20",
  low: "bg-sky-500/10 text-sky-500 ring-sky-500/20",
};

export function Badge({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium capitalize ring-1 ring-inset",
        className,
      )}
    >
      {children}
    </span>
  );
}

export function StatusBadge({ status }: { status: Status }) {
  return <Badge className={STATUS_STYLE[status]}>{status}</Badge>;
}

export function PriorityBadge({ priority }: { priority: Priority }) {
  return <Badge className={PRIORITY_STYLE[priority]}>{priority}</Badge>;
}

/** Health / progress bar, colored by value. */
export function HealthBar({ value }: { value: number }) {
  const color = value >= 85 ? "bg-emerald-500" : value >= 60 ? "bg-amber-500" : "bg-destructive";
  return (
    <div className="h-1.5 w-full overflow-hidden rounded-full bg-muted">
      <div className={cn("h-full rounded-full transition-all", color)} style={{ width: `${value}%` }} />
    </div>
  );
}
