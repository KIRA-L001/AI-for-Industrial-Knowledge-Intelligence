"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { useApi, type Page } from "@/lib/hooks/use-api";

export type WorkOrderStatus =
  | "draft" | "pending_approval" | "approved" | "assigned" | "scheduled"
  | "in_progress" | "waiting_parts" | "waiting_approval" | "completed"
  | "cancelled" | "closed";

export interface WorkOrderEvent {
  id: string;
  kind: string;
  from_status: string | null;
  to_status: string | null;
  note: string | null;
  actor_id: string | null;
  created_at: string;
}

export interface WorkOrder {
  id: string;
  code: string;
  title: string;
  description: string | null;
  status: WorkOrderStatus;
  maintenance_type: string;
  priority: string;
  equipment_id: string | null;
  assigned_to: string | null;
  due_date: string | null;
  scheduled_for: string | null;
  estimated_minutes: number | null;
  actual_minutes: number | null;
  cost_estimate: number | null;
  final_cost: number | null;
  details: Record<string, unknown>;
  ai_summary: string | null;
  created_at: string;
  events: WorkOrderEvent[];
}

export interface WorkOrderAnalytics {
  total: number;
  by_status: Record<string, number>;
  by_type: Record<string, number>;
  open_count: number;
  overdue_count: number;
  completion_rate: number;
  mttr_minutes: number | null;
  downtime_minutes: number;
  total_cost: number;
}

export function useWorkOrders() {
  const api = useApi();
  return useQuery({
    queryKey: ["work-orders"],
    queryFn: () => api<Page<WorkOrder>>("/maintenance/work-orders?limit=200"),
  });
}

/** Engineer view: only work orders assigned to `userId`. */
export function useMyWorkOrders(userId: string | undefined) {
  const api = useApi();
  return useQuery({
    queryKey: ["work-orders", "mine", userId],
    queryFn: () =>
      api<Page<WorkOrder>>(
        `/maintenance/work-orders?limit=200&assigned_to=${userId}`
      ),
    enabled: !!userId,
  });
}

export function useMaintenanceAnalytics() {
  const api = useApi();
  return useQuery({
    queryKey: ["maintenance-analytics"],
    queryFn: () => api<WorkOrderAnalytics>("/maintenance/analytics"),
  });
}

export function useCreateWorkOrder() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: {
      title: string;
      maintenance_type?: string;
      priority?: string;
      due_date?: string;
      details?: Record<string, unknown>;
    }) =>
      api<WorkOrder>("/maintenance/work-orders", { method: "POST", body }),
    onSuccess: () => invalidate(qc),
  });
}

export function useTransitionWorkOrder() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({
      id, to_status, actual_minutes, final_cost, note,
    }: {
      id: string;
      to_status: WorkOrderStatus;
      actual_minutes?: number;
      final_cost?: number;
      note?: string;
    }) =>
      api<WorkOrder>(`/maintenance/work-orders/${id}/transition`, {
        method: "POST",
        body: { to_status, actual_minutes, final_cost, note },
      }),
    onSuccess: () => invalidate(qc),
  });
}

export function useAssignWorkOrder() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, assigned_to }: { id: string; assigned_to: string }) =>
      api<WorkOrder>(`/maintenance/work-orders/${id}/assign`, {
        method: "POST",
        body: { assigned_to },
      }),
    onSuccess: () => invalidate(qc),
  });
}

export function useDeleteWorkOrder() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/maintenance/work-orders/${id}`, { method: "DELETE" }),
    onSuccess: () => invalidate(qc),
    onError: (err) => window.alert(err instanceof Error ? err.message : "Delete failed"),
  });
}

function invalidate(qc: ReturnType<typeof useQueryClient>) {
  qc.invalidateQueries({ queryKey: ["work-orders"] });
  qc.invalidateQueries({ queryKey: ["maintenance-analytics"] });
}
