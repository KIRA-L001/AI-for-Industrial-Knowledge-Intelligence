"use client";

import { Bot, Send, Trash2, User } from "lucide-react";
import { useCallback, useEffect, useRef, useState, type FormEvent } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import "katex/dist/katex.min.css";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { cn } from "@/lib/utils";
import { useAuthStore } from "@/lib/auth-store";
import { streamSSE } from "@/lib/api";
import { useKira, type Citation, type ChatTurn } from "@/lib/hooks/use-copilot";

const STORAGE_KEY = "kira-copilot-messages";

function loadMessages(userId: string | undefined): DisplayMessage[] {
  if (!userId) return [];
  try {
    const raw = localStorage.getItem(`${STORAGE_KEY}:${userId}`);
    if (!raw) return [];
    const parsed = JSON.parse(raw) as DisplayMessage[];
    // Drop any message left mid-stream so it doesn't get stuck "typing".
    return parsed.map((m) => ({ ...m, streaming: false }));
  } catch {
    return [];
  }
}

function saveMessages(userId: string | undefined, messages: DisplayMessage[]) {
  if (!userId) return;
  try {
    localStorage.setItem(`${STORAGE_KEY}:${userId}`, JSON.stringify(messages));
  } catch {
    // ignore quota / serialization errors
  }
}

interface DisplayMessage extends ChatTurn {
  intent?: string;
  confidence?: number;
  confidenceLabel?: string;
  citations?: Citation[];
  resources?: string[];
  steps?: string[];
  streaming?: boolean;
}

const CONFIDENCE_STYLES: Record<string, string> = {
  high: "bg-green-500/15 text-green-500",
  medium: "bg-amber-500/15 text-amber-500",
  low: "bg-destructive/15 text-destructive",
};

// Friendly resource chip styling (informational only).
const RESOURCE_META: Record<string, { icon: string; cls: string }> = {
  Documents: { icon: "📄", cls: "bg-sky-500/15 text-sky-400" },
  Compliance: { icon: "🛡", cls: "bg-violet-500/15 text-violet-400" },
  Maintenance: { icon: "🔧", cls: "bg-orange-500/15 text-orange-400" },
  Equipment: { icon: "🛠", cls: "bg-emerald-500/15 text-emerald-400" },
  "Knowledge Graph": { icon: "🧠", cls: "bg-fuchsia-500/15 text-fuchsia-400" },
  Analytics: { icon: "📊", cls: "bg-blue-500/15 text-blue-400" },
  Web: { icon: "🌐", cls: "bg-teal-500/15 text-teal-400" },
  Reports: { icon: "📝", cls: "bg-rose-500/15 text-rose-400" },
};

export default function CopilotPage() {
  const kira = useKira();
  const token = useAuthStore((s) => s.accessToken);
  const userId = useAuthStore((s) => s.user?.id);
  const [messages, setMessages] = useState<DisplayMessage[]>([]);
  const [input, setInput] = useState("");
  const [thinking, setThinking] = useState<string[]>([]);
  const abortRef = useRef(false);

  // Restore the previous conversation for this user (survives navigation/reload).
  useEffect(() => {
    setMessages(loadMessages(userId));
  }, [userId]);

  // Persist the conversation so it isn't lost on page change or refresh.
  useEffect(() => {
    saveMessages(userId, messages);
  }, [userId, messages]);

  const clearChat = useCallback(() => {
    setMessages([]);
    setThinking([]);
    abortRef.current = true;
    if (userId) {
      try {
        localStorage.removeItem(`${STORAGE_KEY}:${userId}`);
      } catch {
        // ignore
      }
    }
  }, [userId]);

  const send = useCallback(
    async (text: string, history: ChatTurn[]) => {
      setThinking([]);
      abortRef.current = false;
      const steps: string[] = [];

      try {
        await streamSSE(
          "/chat/kira/stream",
          { message: text, history },
          (data: any) => {
            if (abortRef.current) return;
            if (data?.type === "step" && data.step) {
              steps.push(data.step);
              setThinking([...steps]);
            } else if (data?.type === "answer" && typeof data.token === "string") {
              setThinking([]);
              setMessages((prev) => {
                const copy = [...prev];
                const last = copy[copy.length - 1];
                if (last?.role === "assistant" && last.streaming) {
                  copy[copy.length - 1] = {
                    ...last,
                    content: last.content + data.token,
                  };
                }
                return copy;
              });
            } else if (data?.type === "meta") {
              setThinking([]);
              setMessages((prev) => {
                const copy = [...prev];
                const last = copy[copy.length - 1];
                if (last?.role === "assistant" && last.streaming) {
                  copy[copy.length - 1] = {
                    ...last,
                    resources: data.resources ?? [],
                    citations: data.citations ?? [],
                    confidence: data.confidence ?? 0,
                    confidenceLabel: data.confidence_label ?? "low",
                  };
                }
                return copy;
              });
            }
          },
          token,
        );
      } catch {
        setMessages((prev) => [
          ...prev,
          { role: "assistant", content: "Sorry, something went wrong answering that." },
        ]);
      } finally {
        setThinking([]);
      }
    },
    [token],
  );

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    const text = input.trim();
    if (!text || kira.isPending) return;

    const history: ChatTurn[] = messages
      .filter((m) => !m.streaming)
      .map((m) => ({ role: m.role, content: m.content }));

    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setMessages((prev) => [
      ...prev,
      { role: "assistant", content: "", streaming: true, steps: [] },
    ]);
    setInput("");
    await send(text, history);
    // finalize streaming message
    setMessages((prev) =>
      prev.map((m, i) =>
        i === prev.length - 1 && m.streaming ? { ...m, streaming: false } : m,
      ),
    );
  }

  return (
    <div className="mx-auto flex h-[calc(100vh-7rem)] max-w-3xl flex-col">
      <div className="flex items-center justify-between pb-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">KIRA</h1>
          <p className="text-sm text-muted-foreground">
            Your Industrial Intelligence Assistant.
          </p>
        </div>
      </div>

      <div className="flex-1 space-y-6 overflow-auto rounded-xl border border-border bg-card p-6">
        {messages.length === 0 && (
          <div className="space-y-3 pt-10 text-center">
            <p className="text-sm text-muted-foreground">
              Ask KIRA anything — equipment, maintenance, compliance, engineering
              knowledge, internal documents, or live industry news.
            </p>
            <p className="text-xs text-muted-foreground">
              No agent to pick. KIRA silently orchestrates the right tools for you.
            </p>
          </div>
        )}
        {messages.map((m, i) => (
          <div key={i} className="flex gap-3">
            <div className="mt-1 shrink-0">
              {m.role === "user" ? (
                <User className="h-5 w-5 text-muted-foreground" />
              ) : (
                <Bot className="h-5 w-5 text-primary" />
              )}
            </div>
            <div className="min-w-0 flex-1 space-y-2">
              {m.role === "assistant" ? (
                <div className="prose prose-sm dark:prose-invert max-w-none">
                  <ReactMarkdown
                    remarkPlugins={[remarkGfm, remarkMath]}
                    rehypePlugins={[rehypeKatex]}
                  >
                    {m.content}
                  </ReactMarkdown>
                </div>
              ) : (
                <p className="whitespace-pre-wrap text-sm leading-relaxed">{m.content}</p>
              )}

              {m.role === "assistant" && m.resources && m.resources.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {m.resources.map((r) => {
                    const meta = RESOURCE_META[r] ?? { icon: "•", cls: "bg-muted text-muted-foreground" };
                    return (
                      <span
                        key={r}
                        className={cn(
                          "rounded-full px-2 py-0.5 text-xs",
                          meta.cls,
                        )}
                      >
                        {meta.icon} {r}
                      </span>
                    );
                  })}
                </div>
              )}

              {m.role === "assistant" && m.confidenceLabel && !m.streaming && (
                <span
                  className={cn(
                    "rounded px-2 py-0.5 text-xs capitalize",
                    CONFIDENCE_STYLES[m.confidenceLabel] ?? "",
                  )}
                >
                  {m.confidenceLabel} confidence ({Math.round((m.confidence ?? 0) * 100)}%)
                </span>
              )}

              {m.citations && m.citations.length > 0 && (
                <div className="space-y-1 border-l-2 border-border pl-3">
                  <p className="text-xs font-medium text-muted-foreground">Sources</p>
                  {m.citations.map((c) => (
                    <p key={c.chunk_id} className="text-xs text-muted-foreground">
                      [{c.index}] {c.text.slice(0, 140)}
                      {c.text.length > 140 ? "…" : ""}
                    </p>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}

        {thinking.length > 0 && (
          <div className="flex gap-3">
            <div className="mt-1 shrink-0">
              <Bot className="h-5 w-5 animate-pulse text-primary" />
            </div>
            <div className="flex-1 space-y-1 text-sm text-muted-foreground">
              {thinking.map((s, i) => (
                <div key={i} className="flex items-center gap-2">
                  <span className="text-primary">✓</span>
                  <span>{s}</span>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>

      <form onSubmit={onSubmit} className="flex gap-2 pt-4">
        <Input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask KIRA anything…"
          disabled={kira.isPending}
        />
        <Button
          type="button"
          variant="outline"
          size="icon"
          onClick={clearChat}
          disabled={kira.isPending || messages.length === 0}
          aria-label="Clear conversation"
          title="Clear conversation"
        >
          <Trash2 className="h-4 w-4" />
        </Button>
        <Button type="submit" size="icon" disabled={kira.isPending || !input.trim()}>
          <Send className="h-4 w-4" />
        </Button>
      </form>
    </div>
  );
}
