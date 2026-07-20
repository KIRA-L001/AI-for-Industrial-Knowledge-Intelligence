"use client";

import { Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Table, TBody, TD, TH, THead, TR } from "@/components/ui/table";
import { useCreateEquipment, useDeleteEquipment, useEquipment } from "@/lib/hooks/use-catalog";
import { hasPermission, usePermissions } from "@/lib/hooks/use-permissions";

// UI label → backend EquipmentStatus value.
const STATUS_OPTIONS = [
  { value: "operational", label: "Operational" },
  { value: "degraded", label: "Warning" },
  { value: "offline", label: "Not working" },
] as const;

const CRITICALITY_OPTIONS = ["critical", "high", "medium", "low"] as const;

const selectCls =
  "h-10 rounded-md border border-input bg-background px-3 text-sm capitalize outline-none focus:border-primary";

export default function EquipmentPage() {
  const { data, isLoading } = useEquipment();
  const create = useCreateEquipment();
  const del = useDeleteEquipment();
  const { data: perms } = usePermissions();
  // Deletion is lead-only (backend enforces `equipment.delete`).
  const canDelete = hasPermission(perms?.permissions, "equipment.delete");
  const [form, setForm] = useState({
    tag: "",
    name: "",
    equipment_type: "",
    status: "operational",
    criticality: "medium",
  });

  const set = (key: keyof typeof form) =>
    (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
      setForm((f) => ({ ...f, [key]: e.target.value }));

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!form.tag || !form.name) return;
    await create.mutateAsync({ ...form, equipment_type: form.equipment_type || undefined });
    setForm((f) => ({ ...f, tag: "", name: "", equipment_type: "" }));
  }

  function onDelete(id: string, tag: string) {
    // Native confirm beats a custom dialog for a destructive one-off.
    if (window.confirm(`Delete equipment ${tag}? This cannot be undone.`)) {
      del.mutate(id);
    }
  }

  const statusLabel = (s: string) =>
    STATUS_OPTIONS.find((o) => o.value === s)?.label ?? s;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Equipment</h1>
        <p className="text-sm text-muted-foreground">Industrial assets in your organization.</p>
      </div>

      <form onSubmit={onSubmit} className="flex flex-wrap items-end gap-3">
        <div className="space-y-1">
          <label className="text-xs text-muted-foreground">Tag</label>
          <Input value={form.tag} onChange={set("tag")} placeholder="P-101" className="w-32" />
        </div>
        <div className="space-y-1">
          <label className="text-xs text-muted-foreground">Name</label>
          <Input value={form.name} onChange={set("name")} placeholder="Feed Pump" className="w-48" />
        </div>
        <div className="space-y-1">
          <label className="text-xs text-muted-foreground">Type</label>
          <Input
            value={form.equipment_type}
            onChange={set("equipment_type")}
            placeholder="Centrifugal Pump"
            className="w-44"
          />
        </div>
        <div className="space-y-1">
          <label className="text-xs text-muted-foreground">Status</label>
          <select value={form.status} onChange={set("status")} className={selectCls}>
            {STATUS_OPTIONS.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </select>
        </div>
        <div className="space-y-1">
          <label className="text-xs text-muted-foreground">Criticality</label>
          <select value={form.criticality} onChange={set("criticality")} className={selectCls}>
            {CRITICALITY_OPTIONS.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
        <Button type="submit" disabled={create.isPending}>
          {create.isPending ? "Adding…" : "Add equipment"}
        </Button>
      </form>

      {isLoading ? (
        <p className="text-sm text-muted-foreground">Loading…</p>
      ) : (
        <Table>
          <THead>
            <TR>
              <TH>Tag</TH>
              <TH>Name</TH>
              <TH>Type</TH>
              <TH>Status</TH>
              <TH>Criticality</TH>
              <TH className="w-12 text-right">Actions</TH>
            </TR>
          </THead>
          <TBody>
            {(data?.items ?? []).map((e) => (
              <TR key={e.id}>
                <TD className="font-medium">{e.tag}</TD>
                <TD>{e.name}</TD>
                <TD>{e.equipment_type ?? "—"}</TD>
                <TD>{statusLabel(e.status)}</TD>
                <TD className="capitalize">{e.criticality}</TD>
                <TD className="text-right">
                  {canDelete && (
                    <button
                      aria-label={`Delete ${e.tag}`}
                      title="Delete"
                      disabled={del.isPending}
                      onClick={() => onDelete(e.id, e.tag)}
                      className="rounded-md p-2 text-muted-foreground transition-colors hover:bg-destructive/10 hover:text-destructive disabled:opacity-50"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  )}
                </TD>
              </TR>
            ))}
            {data?.items.length === 0 && (
              <TR>
                <TD className="text-muted-foreground" colSpan={6}>
                  No equipment yet.
                </TD>
              </TR>
            )}
          </TBody>
        </Table>
      )}
    </div>
  );
}
