"use client";

import {
  Bell,
  Bot,
  Building2,
  Database,
  Monitor,
  Palette,
  Plug,
  ScrollText,
  Shield,
  Users,
} from "lucide-react";
import { useState } from "react";

import { Badge, Panel, Reveal } from "@/components/dashboard/primitives";
import { SettingsSection } from "@/components/settings/settings-section";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { dashboardRole, useAuthStore } from "@/lib/auth-store";
import { hasPermission, usePermissions } from "@/lib/hooks/use-permissions";
import {
  useAdminUsers,
  useAuditLogs,
  useMySessions,
  useOrgSettings,
  useRevokeSession,
  useSetUserActive,
  useSystemInfo,
} from "@/lib/hooks/use-settings";
import { cn } from "@/lib/utils";

// Sidebar entries: config sections (generic forms) + special panels.
// Users & Sessions, Security and Audit Log are admin-only (hidden for engineers).
const NAV = [
  { key: "organization", label: "Organization", icon: Building2 },
  { key: "users", label: "Users & Sessions", icon: Users, adminOnly: true },
  { key: "ai", label: "AI Configuration", icon: Bot },
  { key: "knowledge", label: "Knowledge Base", icon: Database },
  { key: "security", label: "Security", icon: Shield, adminOnly: true },
  { key: "integrations", label: "Integrations", icon: Plug },
  { key: "notifications", label: "Notifications", icon: Bell },
  { key: "appearance", label: "Appearance", icon: Palette },
  { key: "audit", label: "Audit Log", icon: ScrollText, adminOnly: true },
  { key: "system", label: "System", icon: Monitor },
] as const;

type NavEntry = (typeof NAV)[number];
type NavKey = NavEntry["key"];

// Keys hidden from the engineer role (visible to leads/admins only).
const ADMIN_ONLY = new Set<NavKey>(["users", "security", "audit"]);

export default function SettingsPage() {
  const [active, setActive] = useState<NavKey>("organization");
  const [search, setSearch] = useState("");
  const { data: settings } = useOrgSettings();
  const { data: perms } = usePermissions();
  const user = useAuthStore((s) => s.user);
  const isEngineer = dashboardRole(user) === "engineer";

  // Settings search: match section labels + config keys, jump on click.
  const q = search.trim().toLowerCase();
  const visibleNav = isEngineer ? NAV.filter((n) => !ADMIN_ONLY.has(n.key)) : NAV;
  const hits = q
    ? visibleNav.filter(
        (n) =>
          n.label.toLowerCase().includes(q) ||
          Object.keys(settings?.sections[n.key] ?? {}).some((k) =>
            k.replace(/_/g, " ").includes(q),
          ),
      )
    : visibleNav;

  return (
    <div className="space-y-6">
      <Reveal>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
          <p className="text-sm text-muted-foreground">
            Central control panel for {settings?.organization_name ?? "your organization"}.
          </p>
        </div>
      </Reveal>

      <div className="flex flex-col gap-6 lg:flex-row">
        <aside className="w-full shrink-0 space-y-2 lg:w-56">
          <Input
            placeholder="Search settings…"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <nav className="space-y-0.5">
            {hits.map((n) => (
              <button
                key={n.key}
                onClick={() => {
                  setActive(n.key);
                  setSearch("");
                }}
                className={cn(
                  "flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm transition-colors",
                  active === n.key
                    ? "bg-primary text-primary-foreground"
                    : "text-muted-foreground hover:bg-accent hover:text-foreground",
                )}
              >
                <n.icon className="h-4 w-4" />
                {n.label}
              </button>
            ))}
            {hits.length === 0 && (
              <p className="px-3 py-2 text-xs text-muted-foreground">No matching settings.</p>
            )}
          </nav>
        </aside>

        <main className="min-w-0 flex-1">
          {active === "users" ? (
            <UsersPanel canManage={hasPermission(perms?.permissions, "users.update")} />
          ) : active === "audit" ? (
            <AuditPanel enabled={hasPermission(perms?.permissions, "audit.view")} />
          ) : active === "system" ? (
            <SystemPanel />
          ) : (
            <SettingsSection
              section={active}
              values={settings?.sections[active] ?? {}}
              canEdit={hasPermission(
                perms?.permissions,
                settings?.edit_permissions[active] ?? "settings.edit",
              )}
            />
          )}
        </main>
      </div>
    </div>
  );
}

function UsersPanel({ canManage }: { canManage: boolean }) {
  const me = useAuthStore((s) => s.user);
  const { data: users } = useAdminUsers(canManage);
  const { data: sessions } = useMySessions();
  const setActive = useSetUserActive();
  const revoke = useRevokeSession();

  return (
    <div className="space-y-4">
      {canManage && (
        <Panel title="Users" icon={Users}>
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-border text-left text-xs text-muted-foreground">
                <th className="pb-2 font-medium">Name</th>
                <th className="pb-2 font-medium">Email</th>
                <th className="pb-2 font-medium">Role</th>
                <th className="pb-2 font-medium">Status</th>
                <th className="pb-2" />
              </tr>
            </thead>
            <tbody>
              {(users ?? []).map((u) => (
                <tr key={u.id} className="border-b border-border/50">
                  <td className="py-2">{u.full_name}</td>
                  <td className="py-2 text-muted-foreground">{u.email}</td>
                  <td className="py-2 capitalize">{u.role}</td>
                  <td className="py-2">
                    <Badge
                      className={
                        u.is_active
                          ? "bg-emerald-500/10 text-emerald-500 ring-emerald-500/20"
                          : "bg-destructive/10 text-destructive ring-destructive/20"
                      }
                    >
                      {u.is_active ? "active" : "disabled"}
                    </Badge>
                  </td>
                  <td className="py-2 text-right">
                    {u.id !== me?.id && (
                      <Button
                        size="sm"
                        variant="outline"
                        className="h-7 text-xs"
                        disabled={setActive.isPending}
                        onClick={() => setActive.mutate({ id: u.id, is_active: !u.is_active })}
                      >
                        {u.is_active ? "Deactivate" : "Activate"}
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Panel>
      )}

      <Panel title="Active Sessions" icon={Shield}>
        <div className="space-y-2">
          {(sessions ?? []).map((s) => (
            <div
              key={s.id}
              className="flex items-center justify-between rounded-lg border border-border p-3 text-sm"
            >
              <div>
                <p className="font-medium">
                  {s.browser || "Unknown browser"} · {s.os || "Unknown OS"}
                </p>
                <p className="text-xs text-muted-foreground">
                  {s.ip_address} · last active {new Date(s.last_activity).toLocaleString()}
                </p>
              </div>
              <Button
                size="sm"
                variant="outline"
                className="h-7 text-xs"
                disabled={revoke.isPending}
                onClick={() => revoke.mutate(s.id)}
              >
                Revoke
              </Button>
            </div>
          ))}
          {sessions?.length === 0 && (
            <p className="py-4 text-center text-xs text-muted-foreground">No active sessions.</p>
          )}
        </div>
      </Panel>
    </div>
  );
}

function AuditPanel({ enabled }: { enabled: boolean }) {
  const { data: logs } = useAuditLogs(enabled);
  if (!enabled) {
    return (
      <Panel title="Audit Log" icon={ScrollText}>
        <p className="py-4 text-center text-xs text-muted-foreground">
          Requires the audit.view permission.
        </p>
      </Panel>
    );
  }
  return (
    <Panel title="Audit Log" icon={ScrollText}>
      <div className="max-h-[32rem] space-y-1 overflow-y-auto">
        {(logs ?? []).map((l) => (
          <div key={l.id} className="flex items-center gap-3 border-b border-border/50 py-2 text-xs">
            <span className="w-36 shrink-0 text-muted-foreground">
              {new Date(l.created_at).toLocaleString()}
            </span>
            <Badge className="bg-sky-500/10 text-sky-500 ring-sky-500/20">{l.action}</Badge>
            <span className="truncate text-muted-foreground">
              {l.ip_address} {l.device && `· ${l.device}`}
            </span>
          </div>
        ))}
        {logs?.length === 0 && (
          <p className="py-4 text-center text-xs text-muted-foreground">No audit entries.</p>
        )}
      </div>
    </Panel>
  );
}

function SystemPanel() {
  const { data: sys } = useSystemInfo();
  if (!sys) return null;
  const rows: [string, string][] = [
    ["Version", sys.version],
    ["Environment", sys.environment],
    ["Database", sys.database],
    ["Storage used", `${(sys.storage_bytes / 1024 / 1024).toFixed(1)} MB`],
    ["AI queries (since restart)", `${sys.ai_queries_since_restart}`],
    ...Object.entries(sys.counts).map(
      ([k, v]) => [k.replace(/_/g, " "), `${v}`] as [string, string],
    ),
  ];
  return (
    <Panel title="System Information" icon={Monitor}>
      <div className="space-y-2">
        {rows.map(([label, value]) => (
          <div key={label} className="flex justify-between border-b border-border/50 pb-2 text-sm">
            <span className="capitalize text-muted-foreground">{label}</span>
            <span className="font-medium">{value}</span>
          </div>
        ))}
      </div>
    </Panel>
  );
}
