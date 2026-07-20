"use client";

import { useCallback, useEffect, useMemo, useRef } from "react";
import ForceGraph3D, { type ForceGraphMethods } from "react-force-graph-3d";
import * as THREE from "three";

import type { GraphView } from "@/lib/hooks/use-graph";
import { degrees, isAiEdge, nodeColor, nodeRadius } from "@/lib/graph-style";

// react-force-graph mutates node/link objects with x/y/z at runtime.
type GNode = {
  id: string; name: string; label: string; deg: number; r: number;
  x?: number; y?: number; z?: number;
};
type GLink = { source: string; target: string; rel_type: string; ai: boolean };

export interface GraphCanvasHandle {
  focusNode: (id: string) => void;
}

/** 3D force graph: glowing spheres sized by degree, AI edges in pink with
 *  particles, orbit/zoom/drag camera, click-to-select, right-click-to-expand. */
export function GraphCanvas({
  view,
  highlighted,
  frozen,
  onSelect,
  onExpand,
  canvasRef,
}: {
  view: GraphView;
  highlighted: Set<string>;
  frozen: boolean;
  onSelect: (id: string) => void;
  onExpand: (id: string) => void;
  canvasRef?: (h: GraphCanvasHandle) => void;
}) {
  const fg = useRef<ForceGraphMethods<GNode, GLink> | undefined>(undefined);

  const data = useMemo(() => {
    const deg = degrees(view);
    const nodes: GNode[] = view.nodes.map((n) => ({
      id: n.id,
      name: n.name,
      label: n.label,
      deg: deg.get(n.id) ?? 0,
      r: nodeRadius(deg.get(n.id) ?? 0),
    }));
    const links: GLink[] = view.edges.map((e) => ({
      source: e.source,
      target: e.target,
      rel_type: e.rel_type,
      ai: isAiEdge(e.rel_type),
    }));
    return { nodes, links };
  }, [view]);

  // Camera-focus handle for the parent (search / drawer "Focus").
  useEffect(() => {
    if (!canvasRef) return;
    canvasRef({
      focusNode: (id: string) => {
        const n = data.nodes.find((x) => x.id === id);
        if (n && n.x != null && fg.current) {
          const dist = 120;
          const len = Math.hypot(n.x, n.y ?? 0, n.z ?? 0) || 1;
          fg.current.cameraPosition(
            { x: n.x * (1 + dist / len), y: (n.y ?? 0) * (1 + dist / len), z: (n.z ?? 0) * (1 + dist / len) },
            { x: n.x, y: n.y ?? 0, z: n.z ?? 0 },
            1000,
          );
        }
      },
    });
  }, [canvasRef, data.nodes]);

  // Freeze/resume the simulation.
  useEffect(() => {
    if (!fg.current) return;
    if (frozen) fg.current.pauseAnimation();
    else fg.current.resumeAnimation();
  }, [frozen]);

  // Glossy sphere per node (real 3D shading — no gradient tricks needed).
  const nodeObject = useCallback(
    (node: GNode) => {
      const color = nodeColor(node.label);
      const dim = highlighted.size > 0 && !highlighted.has(node.id);
      const mat = new THREE.MeshPhongMaterial({
        color,
        shininess: 90,
        specular: new THREE.Color("#ffffff"),
        emissive: new THREE.Color(color),
        emissiveIntensity: dim ? 0.02 : 0.35,
        transparent: dim,
        opacity: dim ? 0.15 : 1,
      });
      return new THREE.Mesh(new THREE.SphereGeometry(node.r, 24, 24), mat);
    },
    [highlighted],
  );

  return (
    <ForceGraph3D
      ref={fg}
      graphData={data}
      backgroundColor="rgba(0,0,0,0)"
      showNavInfo={false}
      nodeThreeObject={nodeObject}
      nodeLabel={(n: GNode) => `${n.name} · ${n.label}`}
      linkColor={(l: GLink) => (l.ai ? "#ec4899" : "rgba(148,163,184,0.5)")}
      linkWidth={(l: GLink) => (l.ai ? 1.2 : 0.4)}
      linkOpacity={0.35}
      linkDirectionalParticles={(l: GLink) => (l.ai ? 3 : 0)}
      linkDirectionalParticleWidth={1.6}
      onNodeClick={(n: GNode) => onSelect(n.id)}
      onNodeRightClick={(n: GNode) => onExpand(n.id)}
      cooldownTicks={120}
      warmupTicks={30}
    />
  );
}
