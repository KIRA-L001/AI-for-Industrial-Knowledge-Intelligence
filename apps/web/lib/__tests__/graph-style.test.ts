import { describe, expect, it } from "vitest";

import type { GraphView } from "@/lib/hooks/use-graph";
import {
  degrees,
  isAiEdge,
  matchNodes,
  mergeView,
  nodeColor,
  nodeRadius,
  topConnected,
} from "@/lib/graph-style";

const node = (id: string, name = id, label = "equipment") => ({ id, name, label, properties: {} });
const edge = (source: string, target: string, rel_type = "connected_to") => ({ source, target, rel_type });

const VIEW: GraphView = {
  nodes: [node("a", "Pump P-101"), node("b", "Motor M-45", "component"), node("c", "Valve", "sensor")],
  edges: [edge("a", "b"), edge("a", "c"), edge("b", "c")],
};

describe("nodeColor", () => {
  it("maps known labels and falls back", () => {
    expect(nodeColor("equipment")).toBe("#3b82f6");
    expect(nodeColor("FAILURE")).toBe("#ef4444"); // case-insensitive
    expect(nodeColor("mystery")).toBe("#64748b"); // fallback
  });
});

describe("isAiEdge", () => {
  it("flags AI-generated relationships", () => {
    expect(isAiEdge("predicts")).toBe(true);
    expect(isAiEdge("generated_by_AI")).toBe(true);
    expect(isAiEdge("contains")).toBe(false);
  });
});

describe("degrees + nodeRadius", () => {
  it("counts incident edges and scales radius monotonically", () => {
    const d = degrees(VIEW);
    expect(d.get("a")).toBe(2);
    expect(d.get("b")).toBe(2);
    expect(d.get("c")).toBe(2);
    expect(nodeRadius(0)).toBeLessThan(nodeRadius(10));
    expect(nodeRadius(9999)).toBeLessThanOrEqual(14); // clamped
  });
});

describe("topConnected", () => {
  it("returns the most-connected node ids and skips isolated nodes", () => {
    const v: GraphView = { nodes: [...VIEW.nodes, node("lonely")], edges: VIEW.edges };
    const top = topConnected(v, 2);
    expect(top).toHaveLength(2);
    expect(top).not.toContain("lonely");
  });
});

describe("matchNodes", () => {
  it("matches by name/label, empty query returns nothing", () => {
    expect(matchNodes(VIEW, "pump")).toEqual(new Set(["a"]));
    expect(matchNodes(VIEW, "component")).toEqual(new Set(["b"]));
    expect(matchNodes(VIEW, "   ").size).toBe(0);
  });
});

describe("mergeView", () => {
  it("dedupes nodes and edges by identity", () => {
    const extra: GraphView = { nodes: [node("a"), node("d")], edges: [edge("a", "d"), edge("a", "b")] };
    const merged = mergeView(VIEW, extra);
    expect(merged.nodes.map((n) => n.id).sort()).toEqual(["a", "b", "c", "d"]);
    expect(merged.edges).toHaveLength(4); // 3 original + a->d; a->b deduped
  });
});
