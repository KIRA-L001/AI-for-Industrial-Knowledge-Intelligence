"use client";

import { useQuery } from "@tanstack/react-query";

import { useApi } from "@/lib/hooks/use-api";

export interface AnalyticsOverview {
  kpis: { documents: number; equipment: number; projects: number; entities: number };
  document_status: Record<string, number>;
  equipment_status: Record<string, number>;
  equipment_criticality: Record<string, number>;
}

export function useAnalytics() {
  const api = useApi();
  return useQuery({
    queryKey: ["analytics"],
    queryFn: () => api<AnalyticsOverview>("/analytics/overview"),
  });
}

export interface Insight {
  severity: "info" | "warning" | "critical";
  category: string;
  text: string;
}

export interface AnalyticsDashboard {
  generated_at: string;
  executive: {
    plant_health: number | null;
    equipment_availability: number | null;
    maintenance_cost: number;
    open_work_orders: number;
    overdue_work_orders: number;
    compliance_score: number;
    ai_health: number | null;
    active_alerts: number;
  };
  equipment: {
    total: number;
    by_status: Record<string, number>;
    by_criticality: Record<string, number>;
    availability: number | null;
    high_risk: { equipment_id: string; open_violations: number }[];
  };
  maintenance: {
    total: number;
    by_status: Record<string, number>;
    by_type: Record<string, number>;
    open_count: number;
    overdue_count: number;
    completion_rate: number;
    mttr_minutes: number | null;
    total_cost: number;
  };
  compliance: {
    score: number;
    open_count: number;
    by_severity: Record<string, number>;
    by_status: Record<string, number>;
    by_standard: Record<string, number>;
    total_violations: number;
    trend: Record<string, number>;
    ai_summary: string;
  };
  ai: {
    total_queries: number;
    agent_usage: Record<string, number>;
    citation_accuracy: number | null;
    grounding: number | null;
    context_relevance: number | null;
    tool_success_rate: number | null;
    avg_latency_ms: number | null;
  };
  graph: {
    nodes: number;
    edges: number;
    density: number;
    by_entity_type: Record<string, number>;
  };
  insights: Insight[];
}

export function useAnalyticsDashboard() {
  const api = useApi();
  return useQuery({
    queryKey: ["analytics-dashboard"],
    queryFn: () => api<AnalyticsDashboard>("/analytics/dashboard"),
    refetchInterval: 60_000, // near-real-time without a socket
  });
}
