"use client";

import { useQuery } from "@tanstack/react-query";

import { useApi } from "@/lib/hooks/use-api";
import { useAuthStore } from "@/lib/auth-store";

export interface MyPermissions {
  role: string;
  permissions: string[];
}

/** Fetch the current user's effective permissions from the backend (auth source of truth). */
export function usePermissions() {
  const api = useApi();
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated);
  return useQuery({
    queryKey: ["permissions"],
    queryFn: () => api<MyPermissions>("/auth/me/permissions"),
    enabled: isAuthenticated,
    staleTime: 5 * 60_000,
  });
}

/** Whether `permissions` grants `needed` (empty `needed` = always allowed). */
export function hasPermission(permissions: string[] | undefined, needed?: string): boolean {
  if (!needed) return true;
  return !!permissions?.includes(needed);
}
