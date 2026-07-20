"use client";

/** Tiny inline SVG sparkline — no chart lib needed for a 100×28 trend hint. */
export function Sparkline({ values, color = "#3b82f6" }: { values: number[]; color?: string }) {
  if (values.length < 2) {
    return <div className="h-7 text-[10px] text-muted-foreground">not enough data yet</div>;
  }
  const w = 100, h = 28, pad = 2;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const pts = values
    .map((v, i) => {
      const x = pad + (i / (values.length - 1)) * (w - pad * 2);
      const y = h - pad - ((v - min) / span) * (h - pad * 2);
      return `${x},${y}`;
    })
    .join(" ");
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="h-7 w-full" preserveAspectRatio="none">
      <polyline points={pts} fill="none" stroke={color} strokeWidth={1.5}
        strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

/** Bucket completed work orders by day → cumulative/averaged series for sparklines. */
export function woSeries(
  orders: { status: string; created_at: string; final_cost: number | null; actual_minutes: number | null }[],
) {
  const done = orders
    .filter((o) => (o.status === "completed" || o.status === "closed"))
    .sort((a, b) => a.created_at.localeCompare(b.created_at));
  const byDay = new Map<string, { cost: number; minutes: number[]; downtime: number }>();
  for (const o of done) {
    const day = o.created_at.slice(0, 10);
    const b = byDay.get(day) ?? { cost: 0, minutes: [], downtime: 0 };
    b.cost += o.final_cost ?? 0;
    if (o.actual_minutes != null) {
      b.minutes.push(o.actual_minutes);
      b.downtime += o.actual_minutes;
    }
    byDay.set(day, b);
  }
  const days = [...byDay.values()];
  return {
    cost: days.map((d) => d.cost),
    downtime: days.map((d) => d.downtime),
    mttr: days.map((d) => (d.minutes.length ? d.minutes.reduce((a, b) => a + b, 0) / d.minutes.length : 0)),
  };
}
