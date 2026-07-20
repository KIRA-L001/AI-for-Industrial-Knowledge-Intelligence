"use client";

import { Trash2, UserPlus, UserRoundPlus } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Modal } from "@/components/ui/modal";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import {
  useCreateProject,
  useDeleteProject,
  useProjects,
  useUpdateProject,
  type Project,
} from "@/lib/hooks/use-catalog";
import { hasPermission, usePermissions } from "@/lib/hooks/use-permissions";
import {
  useAdminUsers,
  useCreateMember,
  useDeleteUser,
  useSetUserActive,
  type AdminUser,
} from "@/lib/hooks/use-settings";

const STATUS_OPTIONS = ["planning", "active", "on_hold", "completed", "archived"] as const;

const selectCls =
  "h-8 rounded-md border border-input bg-background px-2 text-sm capitalize outline-none focus:border-primary";

export default function ProjectsPage() {
  const { data, isLoading } = useProjects();
  const { data: perms } = usePermissions();
  const canManage = hasPermission(perms?.permissions, "users.read");
  const { data: users } = useAdminUsers(canManage);
  const create = useCreateProject();
  const update = useUpdateProject();
  const del = useDeleteProject();
  const [name, setName] = useState("");
  const [assigning, setAssigning] = useState<Project | null>(null);
  const [creatingMember, setCreatingMember] = useState(false);

  const nameOf = (id: string) =>
    users?.find((u) => u.id === id)?.full_name ?? "Unknown";

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!name) return;
    await create.mutateAsync({ name });
    setName("");
  }

  function onDelete(p: Project) {
    if (window.confirm(`Delete project "${p.name}"? This cannot be undone.`)) {
      del.mutate(p.id);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Team</h1>
        <p className="text-sm text-muted-foreground">Approve join requests, manage members, and group work by project.</p>
      </div>

      {canManage && <PendingApprovals users={users ?? []} />}

      <form onSubmit={onSubmit} className="flex flex-wrap items-end gap-3">
        <div className="space-y-1">
          <label className="text-xs text-muted-foreground">Project name</label>
          <Input value={name} onChange={(e) => setName(e.target.value)} placeholder="Turnaround 2026" className="w-72" />
        </div>
        <Button type="submit" disabled={create.isPending}>
          {create.isPending ? "Creating…" : "New project"}
        </Button>
        {canManage && (
          <Button type="button" variant="outline" className="gap-2 ml-auto" onClick={() => setCreatingMember(true)}>
            <UserRoundPlus className="h-4 w-4" />
            Add team member
          </Button>
        )}
      </form>

      {isLoading ? (
        <p className="text-sm text-muted-foreground">Loading…</p>
      ) : (
        <Table>
          <THead>
            <TR>
              <TH>Name</TH>
              <TH>Status</TH>
              <TH>Engineers</TH>
              <TH>Created</TH>
              <TH className="w-24 text-right">Actions</TH>
            </TR>
          </THead>
          <TBody>
            {(data?.items ?? []).map((p) => (
              <TR key={p.id}>
                <TD className="font-medium">{p.name}</TD>
                <TD>
                  <select
                    value={p.status}
                    disabled={update.isPending}
                    onChange={(e) => update.mutate({ id: p.id, status: e.target.value })}
                    className={selectCls}
                  >
                    {STATUS_OPTIONS.map((s) => (
                      <option key={s} value={s}>
                        {s.replace(/_/g, " ")}
                      </option>
                    ))}
                  </select>
                </TD>
                <TD>
                  {p.member_ids.length ? (
                    <span className="text-sm">
                      {p.member_ids.slice(0, 3).map(nameOf).join(", ")}
                      {p.member_ids.length > 3 && ` +${p.member_ids.length - 3}`}
                    </span>
                  ) : (
                    <span className="text-sm text-muted-foreground">—</span>
                  )}
                </TD>
                <TD>{new Date(p.created_at).toLocaleDateString()}</TD>
                <TD className="text-right">
                  {canManage && (
                    <button
                      aria-label={`Assign engineers to ${p.name}`}
                      title="Assign engineers"
                      onClick={() => setAssigning(p)}
                      className="rounded-md p-2 text-muted-foreground transition-colors hover:bg-accent hover:text-foreground"
                    >
                      <UserPlus className="h-4 w-4" />
                    </button>
                  )}
                  <button
                    aria-label={`Delete ${p.name}`}
                    title="Delete"
                    disabled={del.isPending}
                    onClick={() => onDelete(p)}
                    className="rounded-md p-2 text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive disabled:opacity-50"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </TD>
              </TR>
            ))}
            {data?.items.length === 0 && (
              <TR>
                <TD className="text-muted-foreground" colSpan={5}>
                  No projects yet.
                </TD>
              </TR>
            )}
          </TBody>
        </Table>
      )}

      {assigning && (
        <AssignModal
          project={assigning}
          engineers={users?.filter((u) => u.is_active) ?? []}
          onClose={() => setAssigning(null)}
          onSave={(ids) => {
            update.mutate({ id: assigning.id, member_ids: ids });
            setAssigning(null);
          }}
        />
      )}

      {creatingMember && (
        <CreateMemberModal onClose={() => setCreatingMember(false)} />
      )}
    </div>
  );
}

/** Engineers who registered against this org and await lead approval. */
function PendingApprovals({ users }: { users: AdminUser[] }) {
  const approve = useSetUserActive();
  const reject = useDeleteUser();
  const pending = users.filter((u) => !u.is_active && !u.is_verified);
  if (pending.length === 0) return null;

  return (
    <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-4">
      <p className="mb-3 text-sm font-semibold">
        Pending join requests ({pending.length})
      </p>
      <div className="space-y-2">
        {pending.map((u) => (
          <div key={u.id} className="flex items-center gap-3 rounded-lg border border-border bg-card p-3">
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium">{u.full_name}</p>
              <p className="truncate text-xs text-muted-foreground">{u.email} · wants to join as engineer</p>
            </div>
            <Button size="sm" disabled={approve.isPending}
              onClick={() => approve.mutate({ id: u.id, is_active: true })}>
              Approve
            </Button>
            <Button size="sm" variant="outline" disabled={reject.isPending}
              onClick={() => reject.mutate(u.id)}>
              Cancel
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
}

function AssignModal({
  project,
  engineers,
  onClose,
  onSave,
}: {
  project: Project;
  engineers: AdminUser[];
  onClose: () => void;
  onSave: (ids: string[]) => void;
}) {
  const [selected, setSelected] = useState<Set<string>>(new Set(project.member_ids));

  const toggle = (id: string) =>
    setSelected((s) => {
      const next = new Set(s);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  return (
    <Modal open onClose={onClose} title={`Assign engineers — ${project.name}`}>
      <div className="space-y-1">
        {engineers.length === 0 ? (
          <p className="py-4 text-center text-sm text-muted-foreground">
            No active users found.
          </p>
        ) : (
          engineers.map((u) => (
            <label
              key={u.id}
              className="flex cursor-pointer items-center gap-3 rounded-lg border border-border p-3 transition-colors hover:bg-accent/50"
            >
              <input
                type="checkbox"
                checked={selected.has(u.id)}
                onChange={() => toggle(u.id)}
                className="h-4 w-4 accent-primary"
              />
              <span className="flex-1">
                <span className="block text-sm font-medium">{u.full_name}</span>
                <span className="block text-xs capitalize text-muted-foreground">
                  {u.role} · {u.email}
                </span>
              </span>
            </label>
          ))
        )}
      </div>
      <div className="mt-4 flex justify-end gap-2">
        <Button variant="outline" size="sm" onClick={onClose}>
          Cancel
        </Button>
        <Button size="sm" onClick={() => onSave([...selected])}>
          Save ({selected.size})
        </Button>
      </div>
    </Modal>
  );
}

function CreateMemberModal({ onClose }: { onClose: () => void }) {
  const create = useCreateMember();
  const [form, setForm] = useState({ full_name: "", email: "", password: "", role: "engineer" as const });
  const [error, setError] = useState<string | null>(null);

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
    setForm((f) => ({ ...f, [k]: e.target.value }));

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await create.mutateAsync(form);
      onClose();
    } catch {
      setError("Could not create member. Email may already be in use.");
    }
  }

  return (
    <Modal open onClose={onClose} title="Add team member">
      <form onSubmit={onSubmit} className="space-y-3">
        <div>
          <label className="mb-1 block text-xs text-muted-foreground">Full name</label>
          <Input required value={form.full_name} onChange={set("full_name")} placeholder="Jane Doe" />
        </div>
        <div>
          <label className="mb-1 block text-xs text-muted-foreground">Email</label>
          <Input type="email" required value={form.email} onChange={set("email")} placeholder="jane@plant.com" />
        </div>
        <div>
          <label className="mb-1 block text-xs text-muted-foreground">Temporary password</label>
          <Input type="password" required minLength={8} value={form.password} onChange={set("password")} placeholder="Min. 8 characters" />
        </div>
        <div>
          <label className="mb-1 block text-xs text-muted-foreground">Role</label>
          <select value={form.role} onChange={set("role")} className="h-10 w-full rounded-md border border-input bg-background px-3 text-sm capitalize outline-none focus:border-primary">
            <option value="engineer">Engineer</option>
            <option value="lead">Lead Engineer</option>
          </select>
        </div>
        {error && (
          <p className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
            {error}
          </p>
        )}
        <div className="flex justify-end gap-2 pt-1">
          <Button type="button" variant="outline" size="sm" onClick={onClose}>Cancel</Button>
          <Button type="submit" size="sm" disabled={create.isPending}>
            {create.isPending ? "Creating…" : "Create member"}
          </Button>
        </div>
      </form>
    </Modal>
  );
}
