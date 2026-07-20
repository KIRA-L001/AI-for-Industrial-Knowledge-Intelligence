"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { useApi } from "@/lib/hooks/use-api";

export type SectionValues = Record<string, unknown>;

export interface OrgSettings {
  organization_name: string;
  sections: Record<string, SectionValues>;
  edit_permissions: Record<string, string>;
}

export interface SystemInfo {
  version: string;
  environment: string;
  database: string;
  storage_bytes: number;
  ai_queries_since_restart: number;
  counts: Record<string, number>;
}

export interface AdminUser {
  id: string;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  is_verified: boolean;
  created_at: string;
}

export interface UserSession {
  id: string;
  device: string;
  browser: string;
  os: string;
  ip_address: string;
  last_activity: string;
  created_at: string;
}

export interface AuditLog {
  id: string;
  created_at: string;
  user_id: string | null;
  action: string;
  status: string;
  ip_address: string;
  device: string;
  meta: Record<string, unknown>;
}

export function useOrgSettings() {
  const api = useApi();
  return useQuery({
    queryKey: ["org-settings"],
    queryFn: () => api<OrgSettings>("/settings"),
  });
}

export function useUpdateSettings() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ section, values }: { section: string; values: SectionValues }) =>
      api<SectionValues>(`/settings/${section}`, { method: "PUT", body: values }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["org-settings"] }),
  });
}

export function useResetSettings() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (section: string) =>
      api<SectionValues>(`/settings/${section}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["org-settings"] }),
  });
}

export function useSystemInfo() {
  const api = useApi();
  return useQuery({
    queryKey: ["system-info"],
    queryFn: () => api<SystemInfo>("/settings/system"),
  });
}

export function useAdminUsers(enabled: boolean) {
  const api = useApi();
  return useQuery({
    queryKey: ["admin-users"],
    queryFn: () => api<AdminUser[]>("/admin/users"),
    enabled,
  });
}

export function useSetUserActive() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      api<AdminUser>(`/admin/users/${id}/activate`, { method: "POST", body: { is_active } }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-users"] }),
  });
}

/** Remove a user (e.g. reject a pending join request). */
export function useDeleteUser() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/admin/users/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-users"] }),
  });
}

export function useCreateMember() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body: { full_name: string; email: string; password: string; role: "lead" | "engineer" }) =>
      api<AdminUser>("/admin/users/create", { method: "POST", body }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["admin-users"] }),
  });
}

export function useMySessions() {
  const api = useApi();
  return useQuery({
    queryKey: ["my-sessions"],
    queryFn: () => api<UserSession[]>("/auth/sessions"),
  });
}

export function useRevokeSession() {
  const api = useApi();
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/auth/sessions/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["my-sessions"] }),
  });
}

export function useAuditLogs(enabled: boolean) {
  const api = useApi();
  return useQuery({
    queryKey: ["audit-logs"],
    queryFn: () => api<AuditLog[]>("/admin/audit?limit=100"),
    enabled,
  });
}
