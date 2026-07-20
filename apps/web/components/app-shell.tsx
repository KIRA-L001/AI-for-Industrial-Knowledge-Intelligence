"use client";

import {
  BarChart3,
  Bell,
  Book,
  Bot,
  Boxes,
  ChevronsLeft,
  Command,
  FileText,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquare,
  Moon,
  Network,
  Search,
  Settings,
  ShieldCheck,
  Sun,
  Users,
  Wrench,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { useEffect, useRef, useState, type ComponentType, type ReactNode } from "react";

import { dashboardRole, roleTitle, useAuthStore, type DashboardRole } from "@/lib/auth-store";
import { useAnalyticsDashboard } from "@/lib/hooks/use-analytics";
import { useAdminUsers, useDeleteUser, useSetUserActive } from "@/lib/hooks/use-settings";
import { hasPermission, usePermissions } from "@/lib/hooks/use-permissions";
import { cn } from "@/lib/utils";

type NavItem = {
  href: string;
  label: string;
  icon: ComponentType<{ className?: string }>;
  // Required backend permission; omit for always-visible items (e.g. Dashboard).
  permission?: string;
};

/** Sidebar nav differs by role (chosen at signup). Items are additionally
 *  hidden when the user lacks the backing permission. */
const NAV: Record<DashboardRole, NavItem[]> = {
  lead: [
    { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { href: "/equipment", label: "Equipment", icon: Boxes, permission: "equipment.view" },
    { href: "/maintenance", label: "Maintenance", icon: Wrench, permission: "maintenance.view" },
    { href: "/documents", label: "Documents", icon: FileText, permission: "documents.view" },
    { href: "/graph", label: "Knowledge Graph", icon: Network, permission: "graph.view" },
    { href: "/compliance", label: "Compliance", icon: ShieldCheck, permission: "compliance.view" },
    { href: "/analytics", label: "Analytics", icon: BarChart3, permission: "analytics.view" },
    { href: "/projects", label: "Team", icon: Users, permission: "users.read" },
    { href: "/copilot", label: "AI Copilot", icon: MessageSquare, permission: "ai.use" },
    { href: "/guide", label: "User Guide", icon: Book },
    { href: "/settings", label: "Settings", icon: Settings, permission: "settings.view" },
  ],
  engineer: [
    { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { href: "/equipment", label: "My Equipment", icon: Boxes, permission: "equipment.view" },
    { href: "/maintenance", label: "Work Orders", icon: Wrench, permission: "maintenance.view" },
    { href: "/documents", label: "Documents", icon: FileText, permission: "documents.view" },
    { href: "/graph", label: "Knowledge Graph", icon: Network, permission: "graph.view" },
    { href: "/copilot", label: "AI Assistant", icon: Bot, permission: "ai.use" },
    { href: "/guide", label: "User Guide", icon: Book },
    { href: "/settings", label: "Settings", icon: Settings, permission: "settings.view" },
  ],
};

function ThemeToggle() {
  const { theme, setTheme } = useTheme();
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  return (
    <button
      aria-label="Toggle theme"
      onClick={() => setTheme(theme === "dark" ? "light" : "dark")}
      className="grid h-9 w-9 place-items-center rounded-lg text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
    >
      {mounted && theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
    </button>
  );
}

/** Global page search: filters nav pages; Enter opens the first match. */
function GlobalSearch({ items }: { items: NavItem[] }) {
  const router = useRouter();
  const [q, setQ] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        inputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const hits = q.trim()
    ? items.filter((i) => i.label.toLowerCase().includes(q.trim().toLowerCase()))
    : [];

  const go = (href: string) => {
    setQ("");
    inputRef.current?.blur();
    router.push(href);
  };

  return (
    <div className="relative hidden max-w-md flex-1 sm:block">
      <label className="relative flex items-center">
        <Search className="pointer-events-none absolute left-3 h-4 w-4 text-muted-foreground" />
        <input
          ref={inputRef}
          value={q}
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && hits[0]) go(hits[0].href);
            if (e.key === "Escape") setQ("");
          }}
          placeholder="Search pages…"
          className="h-9 w-full rounded-lg border border-border bg-muted/40 pl-9 pr-16 text-sm outline-none transition-colors focus:border-primary focus:bg-background"
        />
        <kbd className="absolute right-2 inline-flex items-center gap-0.5 rounded border border-border bg-background px-1.5 text-[10px] text-muted-foreground">
          <Command className="h-3 w-3" />K
        </kbd>
      </label>
      {hits.length > 0 && (
        <div className="absolute left-0 right-0 top-11 z-50 overflow-hidden rounded-lg border border-border bg-card shadow-xl">
          {hits.map(({ href, label, icon: Icon }) => (
            <button
              key={href}
              onMouseDown={() => go(href)}
              className="flex w-full items-center gap-3 px-3 py-2.5 text-sm text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
            >
              <Icon className="h-4 w-4" />
              {label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

/** Notification bell: live alerts + pending engineer join requests (leads). */
function Notifications({ enabled, canApprove }: { enabled: boolean; canApprove: boolean }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const { data } = useAnalyticsDashboard();
  const { data: users } = useAdminUsers(canApprove);
  const setActive = useSetUserActive();
  const removeUser = useDeleteUser();
  if (!enabled && !canApprove) return null;

  // Pending join request = registered against this org, never approved.
  const pending = (users ?? []).filter((u) => !u.is_active && !u.is_verified);
  const alerts = (data?.executive.active_alerts ?? 0) + pending.length;
  const insights = (data?.insights ?? []).slice(0, 6);

  const handleOpen = () => {
    setOpen((o) => !o);
  };

  return (
    <div className="relative">
      <button
        aria-label="Notifications"
        onClick={handleOpen}
        className="relative grid h-9 w-9 place-items-center rounded-lg text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
      >
        <Bell className="h-4 w-4" />
        {alerts > 0 && (
          <span className="absolute right-1.5 top-1 grid h-4 min-w-4 place-items-center rounded-full bg-destructive px-1 text-[9px] font-semibold text-white">
            {alerts}
          </span>
        )}
      </button>
      {open && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} />
          <div className="absolute right-0 top-11 z-50 w-80 overflow-hidden rounded-lg border border-border bg-card shadow-xl">
            <p className="border-b border-border px-4 py-2.5 text-xs font-semibold">
              Alerts ({alerts})
            </p>
            {pending.map((u) => (
              <div
                key={u.id}
                className="flex items-center gap-2 border-b border-border/50 px-4 py-2.5"
              >
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-medium">{u.full_name}</p>
                  <p className="truncate text-[11px] text-muted-foreground">
                    {u.email} · wants to join as engineer
                  </p>
                </div>
                <button
                  disabled={setActive.isPending}
                  onClick={() => setActive.mutate({ id: u.id, is_active: true })}
                  className="rounded-md bg-primary px-2 py-1 text-[11px] font-medium text-primary-foreground hover:opacity-90 disabled:opacity-50"
                >
                  Approve
                </button>
                <button
                  disabled={removeUser.isPending}
                  onClick={() => removeUser.mutate(u.id)}
                  className="rounded-md border border-border px-2 py-1 text-[11px] text-muted-foreground hover:bg-destructive/10 hover:text-destructive disabled:opacity-50"
                >
                  Cancel
                </button>
              </div>
            ))}
            {insights.length === 0 && pending.length === 0 ? (
              <p className="px-4 py-6 text-center text-xs text-muted-foreground">
                All clear — no active alerts.
              </p>
            ) : (
              insights.map((i, n) => (
                <button
                  key={n}
                  onClick={() => {
                    setOpen(false);
                    router.push(i.category === "compliance" ? "/compliance" : "/analytics");
                  }}
                  className="flex w-full items-start gap-2 border-b border-border/50 px-4 py-2.5 text-left transition-colors hover:bg-accent"
                >
                  <span
                    className={cn(
                      "mt-1 h-2 w-2 shrink-0 rounded-full",
                      i.severity === "critical" ? "bg-destructive"
                        : i.severity === "warning" ? "bg-amber-500" : "bg-sky-500",
                    )}
                  />
                  <span className="text-xs text-muted-foreground">{i.text}</span>
                </button>
              ))
            )}
          </div>
        </>
      )}
    </div>
  );
}

function SidebarContent({
  role,
  collapsed,
  onNavigate,
}: {
  role: DashboardRole;
  collapsed: boolean;
  onNavigate?: () => void;
}) {
  const pathname = usePathname();
  const user = useAuthStore((s) => s.user);
  const { data: perms } = usePermissions();
  // Hide items the user can't access. Until permissions load, show all (backend
  // still enforces access; this only trims the menu).
  const items = perms
    ? NAV[role].filter((i) => hasPermission(perms.permissions, i.permission))
    : NAV[role];
  const name = user?.full_name ?? "";
  return (
    <div className="flex h-full flex-col">
      <div className={cn("flex h-16 items-center gap-2.5 px-6", collapsed && "justify-center px-0")}>
        <div className="grid h-8 w-8 shrink-0 place-items-center rounded-lg bg-gradient-to-br from-primary to-blue-400 text-primary-foreground shadow-card">
          <Network className="h-4 w-4" />
        </div>
        {!collapsed && (
          <span className="text-lg font-semibold tracking-tight">
            KIRA
            <span className="ml-2 rounded-full border border-border bg-muted px-1.5 py-0.5 align-middle text-[9px] font-medium uppercase tracking-wider text-muted-foreground">
              Industrial AI
            </span>
          </span>
        )}
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-2">
        {items.map(({ href, label, icon: Icon }) => {
          const active = pathname === href || pathname.startsWith(`${href}/`);
          return (
            <Link
              key={`${href}-${label}`}
              href={href}
              onClick={onNavigate}
              title={collapsed ? label : undefined}
              className={cn(
                "relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm transition-colors duration-150",
                collapsed && "justify-center px-0",
                active
                  ? "bg-primary/10 font-medium text-primary shadow-[inset_2px_0_0_0_hsl(var(--primary))]"
                  : "text-muted-foreground hover:bg-accent hover:text-foreground",
              )}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && label}
            </Link>
          );
        })}
      </nav>

      <div className={cn("border-t border-border p-3", collapsed && "px-2")}>
        <div className={cn("flex items-center gap-3 rounded-lg px-2 py-2", collapsed && "justify-center px-0")}>
          <div className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-primary/10 text-xs font-medium text-primary">
            {name.split(" ").map((w) => w[0]).slice(0, 2).join("").toUpperCase() || "?"}
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <p className="truncate text-sm font-medium">{name || "—"}</p>
              <p className="truncate text-xs text-muted-foreground">{roleTitle(user)}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

/** Authenticated layout: role-aware collapsible sidebar + top bar + mobile drawer. */
export function AppShell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const { isAuthenticated, clear, user } = useAuthStore();
  const { data: perms } = usePermissions();
  const role = dashboardRole(user);
  const [collapsed, setCollapsed] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  // Zustand persist rehydrates after first render — redirecting before that
  // kicks logged-in users to /login on every reload.
  const [hydrated, setHydrated] = useState(false);
  useEffect(() => setHydrated(true), []);

  useEffect(() => {
    if (hydrated && !isAuthenticated) router.replace("/login");
  }, [hydrated, isAuthenticated, router]);

  return (
    <div className="flex min-h-screen">
      {/* Desktop sidebar */}
      <aside
        className={cn(
          "hidden shrink-0 border-r border-border bg-card transition-[width] duration-200 md:block",
          collapsed ? "w-[68px]" : "w-64",
        )}
      >
        <div className="sticky top-0 h-screen">
          <SidebarContent role={role} collapsed={collapsed} />
        </div>
      </aside>

      {/* Mobile drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 md:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setDrawerOpen(false)} />
          <div className="absolute left-0 top-0 h-full w-64 border-r border-border bg-card shadow-xl">
            <button
              aria-label="Close menu"
              onClick={() => setDrawerOpen(false)}
              className="absolute right-3 top-4 text-muted-foreground hover:text-foreground"
            >
              <X className="h-5 w-5" />
            </button>
            <SidebarContent role={role} collapsed={false} onNavigate={() => setDrawerOpen(false)} />
          </div>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-40 flex h-16 items-center gap-3 border-b border-border bg-background/80 px-4 backdrop-blur md:px-6">
          <button
            aria-label="Open menu"
            onClick={() => setDrawerOpen(true)}
            className="grid h-9 w-9 place-items-center rounded-lg text-muted-foreground hover:bg-accent md:hidden"
          >
            <Menu className="h-4 w-4" />
          </button>
          <button
            aria-label="Collapse sidebar"
            onClick={() => setCollapsed((c) => !c)}
            className="hidden h-9 w-9 place-items-center rounded-lg text-muted-foreground hover:bg-accent md:grid"
          >
            <ChevronsLeft className={cn("h-4 w-4 transition-transform", collapsed && "rotate-180")} />
          </button>

          <GlobalSearch items={NAV[role]} />

          <div className="ml-auto flex items-center gap-1">
            <ThemeToggle />
            <Notifications
              enabled={hasPermission(perms?.permissions, "analytics.view")}
              canApprove={hasPermission(perms?.permissions, "users.update")}
            />
            <button
              onClick={() => {
                clear();
                router.replace("/login");
              }}
              aria-label="Log out"
              title="Log out"
              className="grid h-9 w-9 place-items-center rounded-lg text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </header>

        <main className="flex-1 overflow-auto p-4 md:p-6">{children}</main>
      </div>
    </div>
  );
}
