"use client";

import {
  BarChart3, Bot, Boxes, FileText, LayoutDashboard, MessageSquare,
  Network, ShieldCheck, Users, Wrench, type LucideIcon,
} from "lucide-react";

import { Panel, Reveal } from "@/components/dashboard/primitives";
import { dashboardRole, useAuthStore } from "@/lib/auth-store";

type Step = { icon: LucideIcon; title: string; body: string };

const LEAD_STEPS: Step[] = [
  { icon: LayoutDashboard, title: "Start at the Dashboard",
    body: "Your morning glance: plant health, equipment availability, compliance score, open alerts. Anything red or amber is where your day starts. Click any alert to jump straight to it." },
  { icon: Users, title: "Approve your team",
    body: "When an engineer registers with your organization name, a badge appears on the bell. Approve or decline from there, or manage everyone on the Team page. Only approved engineers can log in." },
  { icon: FileText, title: "Upload plant documents",
    body: "Documents → upload manuals, P&IDs, inspection reports, CSVs (PDF/DOCX/XLSX/CSV/images). Text is extracted automatically. Hit Analyze to pull equipment tags and standards into the knowledge graph." },
  { icon: Boxes, title: "Keep the asset register current",
    body: "Equipment is your source of truth for what's in the plant. Add assets, set criticality, and update status. Status changes drive both compliance detection and the live knowledge graph." },
  { icon: Wrench, title: "Oversee maintenance",
    body: "The work-order board shows every job by lane. Create, approve, and assign orders — the system auto-assigns to the least-loaded engineer. Completing a repair restores the asset and clears related violations." },
  { icon: ShieldCheck, title: "Run compliance",
    body: "Click Run Evaluation to scan every asset against your rules. Violations sort into lanes that mirror maintenance progress and auto-close when the underlying issue is fixed. Edit rules any time — no code needed." },
  { icon: BarChart3, title: "Review analytics & export",
    body: "Analytics has the full picture: MTTR, cost, availability, AI quality, per-minute violation trend. Export CSV or generate a PDF report for audits and reviews." },
  { icon: Network, title: "Explore the knowledge graph",
    body: "See how equipment, standards, failures, work orders, technicians, and violations connect. Hit Rebuild after uploading docs or running the simulation to refresh it with the latest state." },
  { icon: MessageSquare, title: "Ask the Copilot",
    body: "Type any question in plain English — 'which pumps are overdue for inspection?', 'what standards apply to P-101?'. Every answer cites its source and shows a confidence score." },
];

const ENGINEER_STEPS: Step[] = [
  { icon: LayoutDashboard, title: "Check your Dashboard",
    body: "Your starting point each shift: assigned work, equipment health, and any alerts on assets you own. It's tuned to your work, not the whole plant." },
  { icon: Wrench, title: "Work your orders",
    body: "Work Orders shows the jobs assigned to you. Move a card through its lanes as you progress — start it, log parts or wait states, then mark it complete with actual time and cost. Completing a repair automatically restores the asset." },
  { icon: Boxes, title: "Update equipment status",
    body: "When you find an asset degraded or offline, set its status on My Equipment. That instantly flags it for compliance and shows it on the plant's live graph — no separate report needed." },
  { icon: FileText, title: "Find the right document",
    body: "Documents holds every manual and report. Search by name, open to read, or upload your own (your uploads stay private to you). Click a filename to download it." },
  { icon: Bot, title: "Ask the AI Assistant",
    body: "Stuck at 2am? Ask in plain English — 'how do I replace the seal on P-101?', 'what's the last repair on this compressor?'. Answers are grounded in your plant's documents with citations you can trust." },
  { icon: Network, title: "Trace connections in the graph",
    body: "The knowledge graph shows what's linked to what — an asset, its failures, the standards that govern it, and past work. Click a node to expand its neighborhood." },
];

export default function GuidePage() {
  const user = useAuthStore((s) => s.user);
  const isEngineer = dashboardRole(user) === "engineer";
  const steps = isEngineer ? ENGINEER_STEPS : LEAD_STEPS;
  const firstName = (user?.full_name ?? "there").split(" ")[0];

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <Reveal>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">User Guide</h1>
          <p className="text-sm text-muted-foreground">
            {isEngineer
              ? `Hi ${firstName} — here's how to run your daily work in KIRA as an engineer.`
              : `Hi ${firstName} — here's how to run your plant in KIRA as a lead.`}
          </p>
        </div>
      </Reveal>

      <Reveal delay={0.05}>
        <Panel className="border-primary/20 bg-primary/[0.03]">
          <p className="text-sm text-muted-foreground">
            <span className="font-medium text-foreground">The 30-second version:</span>{" "}
            {isEngineer
              ? "Check your Dashboard → work your assigned orders → update equipment status as you go → ask the AI Assistant whenever you're stuck. Every answer cites its source."
              : "Start at the Dashboard → approve your team → upload documents and keep equipment current → oversee maintenance and run compliance → review analytics. The Copilot answers anything, with citations."}
          </p>
        </Panel>
      </Reveal>

      <ol className="space-y-3">
        {steps.map((s, i) => (
          <Reveal key={s.title} delay={0.05 + i * 0.04}>
            <Panel className="flex-row gap-4">
              <div className="flex items-start gap-4">
                <div className="flex flex-col items-center gap-1">
                  <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-primary/10 text-primary ring-1 ring-inset ring-primary/15">
                    <s.icon className="h-4 w-4" />
                  </span>
                  <span className="text-xs font-medium tabular-nums text-muted-foreground">
                    {String(i + 1).padStart(2, "0")}
                  </span>
                </div>
                <div className="min-w-0 space-y-1 pt-0.5">
                  <h3 className="text-sm font-semibold tracking-tight">{s.title}</h3>
                  <p className="text-sm leading-relaxed text-muted-foreground">{s.body}</p>
                </div>
              </div>
            </Panel>
          </Reveal>
        ))}
      </ol>

      <Reveal delay={0.1}>
        <p className="pb-2 text-center text-xs text-muted-foreground">
          Stuck on anything? The {isEngineer ? "AI Assistant" : "AI Copilot"} in the sidebar can answer questions about your plant in plain English.
        </p>
      </Reveal>
    </div>
  );
}
