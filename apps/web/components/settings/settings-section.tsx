"use client";

import { useEffect, useState } from "react";

import { Panel } from "@/components/dashboard/primitives";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useResetSettings, useUpdateSettings, type SectionValues } from "@/lib/hooks/use-settings";

const TITLES: Record<string, string> = {
  organization: "Organization",
  ai: "AI Configuration",
  knowledge: "Knowledge Base",
  security: "Security",
  integrations: "Integrations",
  notifications: "Notifications",
  appearance: "Appearance",
};

/** Generic form renderer for a settings section: booleans → toggles,
 *  numbers → number inputs, strings → text inputs, nested objects
 *  (integrations) → grouped sub-forms. Schema comes from the backend. */
export function SettingsSection({
  section,
  values,
  canEdit,
}: {
  section: string;
  values: SectionValues;
  canEdit: boolean;
}) {
  const [draft, setDraft] = useState<SectionValues>(values);
  const [dirty, setDirty] = useState(false);
  const update = useUpdateSettings();
  const reset = useResetSettings();

  useEffect(() => {
    setDraft(values);
    setDirty(false);
  }, [values]);

  const set = (key: string, value: unknown) => {
    setDraft((d) => ({ ...d, [key]: value }));
    setDirty(true);
  };

  return (
    <Panel title={TITLES[section] ?? section}>
      <div className="space-y-4">
        {Object.entries(draft).map(([key, value]) => (
          <Field key={key} name={key} value={value} disabled={!canEdit} onChange={set} />
        ))}
        {!canEdit && (
          <p className="text-xs text-muted-foreground">
            You don&apos;t have permission to edit this section.
          </p>
        )}
        {canEdit && (
          <div className="flex gap-2 pt-2">
            <Button
              size="sm"
              disabled={!dirty || update.isPending}
              onClick={() =>
                update.mutate({ section, values: draft }, { onSuccess: () => setDirty(false) })
              }
            >
              Save changes
            </Button>
            <Button
              size="sm"
              variant="outline"
              disabled={reset.isPending}
              onClick={() => reset.mutate(section)}
            >
              Reset to defaults
            </Button>
          </div>
        )}
      </div>
    </Panel>
  );
}

function Field({
  name,
  value,
  disabled,
  onChange,
  prefix = "",
}: {
  name: string;
  value: unknown;
  disabled: boolean;
  onChange: (key: string, value: unknown) => void;
  prefix?: string;
}) {
  const label = name.replace(/_/g, " ");

  if (typeof value === "boolean") {
    return (
      <label className="flex items-center justify-between text-sm">
        <span className="capitalize text-muted-foreground">{prefix ? `${prefix} ${label}` : label}</span>
        {/* Native checkbox styled as a toggle — no switch lib needed. */}
        <input
          type="checkbox"
          checked={value}
          disabled={disabled}
          onChange={(e) => onChange(name, e.target.checked)}
          className="peer h-5 w-9 appearance-none rounded-full bg-muted transition-colors checked:bg-primary disabled:opacity-50
            before:block before:h-4 before:w-4 before:translate-x-0.5 before:translate-y-0.5 before:rounded-full before:bg-background before:transition-transform checked:before:translate-x-[1.125rem]"
        />
      </label>
    );
  }

  if (typeof value === "number") {
    return (
      <label className="flex items-center justify-between gap-4 text-sm">
        <span className="capitalize text-muted-foreground">{label}</span>
        <Input
          type="number"
          value={value}
          disabled={disabled}
          onChange={(e) => onChange(name, Number(e.target.value))}
          className="h-8 w-32 text-right"
        />
      </label>
    );
  }

  if (typeof value === "string") {
    return (
      <label className="flex items-center justify-between gap-4 text-sm">
        <span className="shrink-0 capitalize text-muted-foreground">{label}</span>
        <Input
          value={value}
          disabled={disabled}
          onChange={(e) => onChange(name, e.target.value)}
          className="h-8 max-w-xs"
        />
      </label>
    );
  }

  // Nested object (integration connector: {enabled, url}).
  if (value && typeof value === "object") {
    const obj = value as Record<string, unknown>;
    return (
      <div className="space-y-2 rounded-lg border border-border p-3">
        <p className="text-sm font-medium capitalize">{label}</p>
        {Object.entries(obj).map(([subKey, subValue]) => (
          <Field
            key={subKey}
            name={subKey}
            value={subValue}
            disabled={disabled}
            onChange={(k, v) => onChange(name, { ...obj, [k]: v })}
          />
        ))}
      </div>
    );
  }

  return null;
}
