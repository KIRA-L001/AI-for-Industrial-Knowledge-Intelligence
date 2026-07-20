"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { useApi, type Page } from "@/lib/hooks/use-api";

export type ViolationStatus =
  | "detected" | "assigned" | "in_progress" | "resolved"
  | "verified" | "closed" | "dismissed";

export interface ViolationEvent {
  id: string;
  kind: string;
  from_status: string | null;
  to_status: string | null;
  note: string | null;
  actor_id: string | null;
  created_at: string;
}

export interface Violation {
  id: string;
  code: string;
  title: string;
  severity: "info" | "warning" | "major" | "critical";
  status: ViolationStatus;
  standard: string;
  rule_id: string | null;
  equipment_id: string | null;
  subject_ref: string;
  assigned_to: string | null;
  due_date: string | null;
  resolution: string | null;
  evidence: Record<string, unknown>;
  ai_summary: string | null;
  created_at: string;
  events: ViolationEvent[];
}

export interface ComplianceRule {
  id: string;
  code: string;
  name: string;
  standard: string;
  condition: string;
  params: Record<string, unknown>;
  severity: string;
  enabled: boolean;
  created_at: string;
}

export interface ComplianceAnalytics {
  score: number;
  open_count: number;
  by_severity: Record<string, number>;
  by_status: Record<string, number>;
  by_standard: Record<string, number>;
  total_violations: number;
  high_risk_equipment: { equipment_id: string; open_violations: number }[];
  trend: Record<string, number>;
  ai_summary: string;
}

export function useViolations() {
  const api = useApi();
  return useQuery({
    queryKey: ["violations"],
    queryFn: () => api<Page<Violation>>("/compliance/violations?limit=200"),
  });
}

export function useComplianceRules() {
  const api = useApi();
  return useQuery({
    queryKey: ["compliance-rules"],
    queryFn: () => api<ComplianceRule[]>("/compliance/rules"),
  });
}

export function useComplianceAnalytics() {
  const api = useApi();
  return useQuery({
    queryKey: ["compliance-analytics"],
    queryFn: () => api<ComplianceAnalytics>("/compliance/analytics"),
  });
}

export function useEvaluateCompliance() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () =>
      api<{ rules_evaluated: number; violations_detected: number; open_total: number }>(
        "/compliance/evaluate",
        { method: "POST" },
      ),
    onSuccess: () => invalidate(qc),
  });
}

export function useTransitionViolation() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, to_status, resolution }: {
      id: string; to_status: ViolationStatus; resolution?: string;
    }) =>
      api<Violation>(`/compliance/violations/${id}/transition`, {
        method: "POST",
        body: { to_status, resolution },
      }),
    onSuccess: () => invalidate(qc),
  });
}

export function useDeleteViolation() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/compliance/violations/${id}`, { method: "DELETE" }),
    onSuccess: () => invalidate(qc),
    onError: (err) => window.alert(err instanceof Error ? err.message : "Delete failed"),
  });
}

function invalidate(qc: ReturnType<typeof useQueryClient>) {
  qc.invalidateQueries({ queryKey: ["violations"] });
  qc.invalidateQueries({ queryKey: ["compliance-analytics"] });
  qc.invalidateQueries({ queryKey: ["compliance-rules"] });
}
