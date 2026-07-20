import { AgentConsole } from "@/components/agent-console";

export default function RcaPage() {
  return (
    <AgentConsole
      title="Ask KIRA — Root Cause Analysis"
      description="Analyze incidents, determine probable root causes, and prevent recurrence."
      placeholder="e.g. Why did the compressor trip during startup?"
    />
  );
}
