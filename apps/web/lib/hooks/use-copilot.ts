"use client";

import { useMutation, useQuery } from "@tanstack/react-query";

import { useApi } from "@/lib/hooks/use-api";

export interface Citation {
  index: number;
  chunk_id: string;
  document_id: string;
  page_number: number | null;
  text: string;
  score: number;
}

export interface KiraResponse {
  answer: string;
  intent: string;
  confidence: number;
  confidence_label: string;
  citations: Citation[];
  resources: string[];
  verified: boolean;
}

export interface KiraStep {
  step: string;
}

export interface AgentInfo {
  key: string;
  title: string;
}

export interface ChatTurn {
  role: "user" | "assistant";
  content: string;
}

/** Deprecated: agents are now internal tools. Returns [] so the UI can drop the selector. */
export function useAgents() {
  const api = useApi();
  return useQuery({
    queryKey: ["agents"],
    queryFn: () => api<AgentInfo[]>("/agents"),
  });
}

/** KIRA: single-assistant structured answer. */
export function useKira() {
  const api = useApi();
  return useMutation({
    mutationFn: (body: { message: string; history: ChatTurn[] }) =>
      api<KiraResponse>("/chat/kira", { method: "POST", body }),
  });
}

/** Legacy single-agent chat (deprecated). */
export function useChat() {
  const api = useApi();
  return useMutation({
    mutationFn: (body: { message: string; agent?: string | null; history: ChatTurn[] }) =>
      api<{ agent: string; answer: string; confidence: number; confidence_label: string; citations: Citation[] }>(
        "/chat",
        { method: "POST", body },
      ),
  });
}
