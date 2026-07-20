"use client";

import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { useKira, type Citation } from "@/lib/hooks/use-copilot";

interface Props {
  title: string;
  description: string;
  placeholder: string;
}

/** A focused KIRA console (no agent selector — KIRA decides tools internally). */
export function AgentConsole({ title, description, placeholder }: Props) {
  const kira = useKira();
  const [input, setInput] = useState("");
  const [answer, setAnswer] = useState<string | null>(null);
  const [confidence, setConfidence] = useState<number | null>(null);
  const [confidenceLabel, setConfidenceLabel] = useState<string | null>(null);
  const [resources, setResources] = useState<string[]>([]);
  const [citations, setCitations] = useState<Citation[]>([]);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text || kira.isPending) return;
    const res = await kira.mutateAsync({ message: text, history: [] });
    setAnswer(res.answer);
    setConfidence(res.confidence);
    setConfidenceLabel(res.confidence_label);
    setResources(res.resources);
    setCitations(res.citations);
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        <p className="text-sm text-muted-foreground">{description}</p>
      </div>
      <form onSubmit={onSubmit} className="flex gap-2">
        <Input value={input} onChange={(e) => setInput(e.target.value)} placeholder={placeholder} />
        <Button type="submit" disabled={kira.isPending || !input.trim()}>
          {kira.isPending ? "Thinking…" : "Ask"}
        </Button>
      </form>
      {answer && (
        <Card>
          <CardContent className="space-y-3 pt-6">
            <div className="flex flex-wrap items-center gap-2">
              {confidenceLabel && (
                <span className="rounded bg-primary/10 px-2 py-0.5 text-xs text-primary">
                  {confidenceLabel} confidence ({Math.round((confidence ?? 0) * 100)}%)
                </span>
              )}
              {resources.map((r) => (
                <span
                  key={r}
                  className="rounded-full bg-muted px-2 py-0.5 text-xs text-muted-foreground"
                >
                  {r}
                </span>
              ))}
            </div>
            <p className="whitespace-pre-wrap text-sm leading-relaxed">{answer}</p>
            {citations.length > 0 && (
              <div className="space-y-1 border-l-2 border-border pl-3">
                <p className="text-xs font-medium text-muted-foreground">Sources</p>
                {citations.map((c) => (
                  <p key={c.chunk_id} className="text-xs text-muted-foreground">
                    [{c.index}] {c.text.slice(0, 160)}
                    {c.text.length > 160 ? "…" : ""}
                  </p>
                ))}
              </div>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
