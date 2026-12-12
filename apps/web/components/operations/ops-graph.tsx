"use client";

import { useEffect, useMemo } from "react";
import {
  Background,
  Controls,
  Handle,
  MarkerType,
  Position,
  ReactFlow,
  useEdgesState,
  useNodesState,
  type Edge,
  type Node,
  type NodeProps,
} from "@xyflow/react";
import "@xyflow/react/dist/style.css";

export type OpsGraphNode = {
  id: string;
  label: string;
  kind: string;
  status?: string | null;
  subtitle?: string | null;
};

export type OpsGraphEdge = {
  id: string;
  source: string;
  target: string;
  label?: string;
  tone?: "default" | "semantic" | "declared" | "physical";
};

function OpsNode({ data }: NodeProps) {
  const node = data as OpsGraphNode & { selected: boolean };
  return (
    <div
      className={`min-w-[150px] max-w-[220px] rounded-lg border px-3 py-2 shadow-sm ${
        node.selected
          ? "border-[var(--accent)] bg-[var(--accent-bg)]"
          : "border-[var(--border)] bg-[var(--surface)]"
      }`}
    >
      <Handle type="target" position={Position.Left} className="!bg-[var(--accent)]" />
      <p className="text-[10px] uppercase tracking-wide text-[var(--muted)]">{node.kind.replaceAll("_", " ")}</p>
      <p className="text-sm font-medium">{node.label}</p>
      {node.status ? (
        <p className="mt-1 text-[11px] text-[var(--muted)]">{node.status.replaceAll("_", " ")}</p>
      ) : null}
      <Handle type="source" position={Position.Right} className="!bg-[var(--accent)]" />
    </div>
  );
}

const nodeTypes = { ops: OpsNode };

function layout(nodes: OpsGraphNode[], edges: OpsGraphEdge[]): { nodes: Node[]; edges: Edge[] } {
  const incoming = new Map<string, number>();
  nodes.forEach((item) => incoming.set(item.id, 0));
  edges.forEach((edge) => incoming.set(edge.target, (incoming.get(edge.target) ?? 0) + 1));
  const layer = new Map<string, number>();
  const queue = nodes.filter((item) => (incoming.get(item.id) ?? 0) === 0).map((item) => item.id);
  queue.forEach((id) => layer.set(id, 0));
  const remaining = new Map(incoming);
  while (queue.length) {
    const current = queue.shift()!;
    const currentLayer = layer.get(current) ?? 0;
    edges
      .filter((edge) => edge.source === current)
      .forEach((edge) => {
        layer.set(edge.target, Math.max(layer.get(edge.target) ?? 0, currentLayer + 1));
        remaining.set(edge.target, (remaining.get(edge.target) ?? 1) - 1);
        if ((remaining.get(edge.target) ?? 0) <= 0 && !queue.includes(edge.target)) {
          queue.push(edge.target);
        }
      });
  }
  nodes.forEach((item) => {
    if (!layer.has(item.id)) layer.set(item.id, 0);
  });
  const buckets = new Map<number, string[]>();
  nodes.forEach((item) => {
    const index = layer.get(item.id) ?? 0;
    buckets.set(index, [...(buckets.get(index) ?? []), item.id]);
  });
  const flowNodes: Node[] = nodes.map((item) => {
    const col = layer.get(item.id) ?? 0;
    const row = (buckets.get(col) ?? []).indexOf(item.id);
    return {
      id: item.id,
      type: "ops",
      position: { x: 40 + col * 230, y: 32 + row * 100 },
      data: { ...item, selected: false },
    };
  });
  const stroke: Record<string, string> = {
    physical: "var(--accent)",
    declared: "var(--muted)",
    semantic: "var(--text)",
    default: "var(--muted)",
  };
  const flowEdges: Edge[] = edges.map((item) => ({
    id: item.id,
    source: item.source,
    target: item.target,
    label: item.label,
    markerEnd: { type: MarkerType.ArrowClosed, color: "var(--muted)" },
    style: { stroke: stroke[item.tone ?? "default"] ?? "var(--muted)" },
    labelStyle: { fill: "var(--muted)", fontSize: 10 },
  }));
  return { nodes: flowNodes, edges: flowEdges };
}

export function OpsGraph({
  nodes,
  edges,
  selectedId,
  onSelect,
}: {
  nodes: OpsGraphNode[];
  edges: OpsGraphEdge[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const laidOut = useMemo(() => layout(nodes, edges), [nodes, edges]);
  const [flowNodes, setNodes, onNodesChange] = useNodesState(laidOut.nodes);
  const [flowEdges, setEdges, onEdgesChange] = useEdgesState(laidOut.edges);

  useEffect(() => {
    setNodes(
      laidOut.nodes.map((node) => ({
        ...node,
        data: { ...node.data, selected: node.id === selectedId },
        selected: node.id === selectedId,
      })),
    );
    setEdges(laidOut.edges);
  }, [laidOut, selectedId, setEdges, setNodes]);

  return (
    <div className="h-[480px] overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface-2)]">
      <ReactFlow
        nodes={flowNodes}
        edges={flowEdges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        nodeTypes={nodeTypes}
        onNodeClick={(_, node) => onSelect(node.id)}
        fitView
        proOptions={{ hideAttribution: true }}
        minZoom={0.35}
        maxZoom={1.6}
      >
        <Background gap={18} color="var(--border)" />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
