"use client";

import { ShieldAlert } from "lucide-react";
import type { ReactNode } from "react";

import { hasPermission, usePermissions } from "@/lib/hooks/use-permissions";

/** Renders children only if the user holds `permission`; otherwise a 403 state.
 *  Backend enforces the real check — this just avoids showing forbidden UI. */
export function PermissionGuard({
  permission,
  children,
}: {
  permission: string;
  children: ReactNode;
}) {
  const { data, isLoading } = usePermissions();

  if (isLoading) return null; // AppShell shows page-level chrome; keep this quiet
  if (!hasPermission(data?.permissions, permission)) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-24 text-center">
        <div className="rounded-full bg-destructive/10 p-4">
          <ShieldAlert className="h-7 w-7 text-destructive" />
        </div>
        <h2 className="text-lg font-semibold">403 — Access denied</h2>
        <p className="max-w-sm text-sm text-muted-foreground">
          You don&apos;t have permission to view this page. Contact an administrator if you
          believe this is a mistake.
        </p>
      </div>
    );
  }
  return <>{children}</>;
}
