/** Shared widget shapes for the dashboards. All data is fetched live —
 * see lib/dashboard-adapt.ts and the dashboard components. */

export type Status = "operational" | "warning" | "critical";
export type Priority = "low" | "medium" | "high";
export type TaskStatus = "todo" | "in_progress" | "review" | "done";

export interface Kpi {
  label: string;
  value: string;
  unit?: string;
  delta?: string;
  trend?: "up" | "down";
  hint?: string;
}

export interface EquipmentItem {
  id: string;
  name: string;
  type: string;
  status: Status;
  health: number; // 0-100
  lastMaintenance: string;
  nextMaintenance: string;
}

export interface Task {
  id: string;
  title: string;
  kind: string;
  priority: Priority;
  status: TaskStatus;
  due: string;
  equipment: string;
}

export interface MaintenanceItem {
  id: string;
  equipment: string;
  kind: string;
  engineer: string;
  due: string;
  priority: Priority;
}

export interface ActivityItem {
  id: string;
  actor: string;
  action: string;
  target: string;
  at: string;
}

export interface Insight {
  id: string;
  kind: "anomaly" | "predictive" | "risk";
  title: string;
  detail: string;
  confidence: number; // 0-100
  at: string;
}

export interface DocItem {
  id: string;
  name: string;
  type: string;
  updated: string;
}

export interface ScheduleItem {
  id: string;
  time: string;
  title: string;
  kind: string;
}

export interface Series {
  name: string;
  value: number;
}
