import { describe, expect, it } from "vitest";

import { deriveHealth, layoutGraph, relTime, toStatus } from "@/lib/dashboard-adapt";

describe("toStatus", () => {
  it("maps backend enum to traffic-light status", () => {
    expect(toStatus("operational")).toBe("operational");
    expect(toStatus("offline")).toBe("critical");
    expect(toStatus("decommissioned")).toBe("critical");
    expect(toStatus("degraded")).toBe("warning");
    expect(toStatus("maintenance")).toBe("warning");
  });
});

describe("deriveHealth", () => {
  it("ranks operational above degraded above offline", () => {
    expect(deriveHealth("operational")).toBeGreaterThan(deriveHealth("degraded"));
    expect(deriveHealth("degraded")).toBeGreaterThan(deriveHealth("offline"));
    expect(deriveHealth("??")).toBe(60); // fallback
  });
});

describe("relTime", () => {
  const now = Date.parse("2024-05-16T12:00:00Z");
  it("formats minutes, hours, days", () => {
    expect(relTime("2024-05-16T11:59:40Z", now)).toBe("just now");
    expect(relTime("2024-05-16T11:30:00Z", now)).toBe("30m ago");
    expect(relTime("2024-05-16T09:00:00Z", now)).toBe("3h ago");
    expect(relTime("2024-05-14T12:00:00Z", now)).toBe("2d ago");
  });
});

describe("layoutGraph", () => {
  it("centers a single node and drops edges to missing nodes", () => {
    const view = {
      nodes: [{ id: "a", label: "Equipment", name: "Pump", properties: {} }],
      edges: [{ source: "a", target: "gone", rel_type: "HAS" }],
    };
    const out = layoutGraph(view);
    expect(out.nodes).toHaveLength(1);
    expect(out.nodes[0]).toMatchObject({ x: 50, y: 50, kind: "equipment", label: "Pump" });
    expect(out.edges).toHaveLength(0); // target not in node set
  });

  it("caps node count", () => {
    const nodes = Array.from({ length: 20 }, (_, i) => ({
      id: `n${i}`, label: "Entity", name: `N${i}`, properties: {},
    }));
    expect(layoutGraph({ nodes, edges: [] }, 8).nodes).toHaveLength(8);
  });
});
