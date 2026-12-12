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
import { mappingLabel } from "@/lib/ontology";
import type { OntologyGraph } from "@/lib/types";

type EntityNodeData = {
  label: string;
  status: string | null;
  selected: boolean;
};

function EntityNode({ data }: NodeProps) {
  const node = data as EntityNodeData;
  return (
    <div
      className={`min-w-[160px] rounded-lg border px-3 py-2 shadow-sm ${
        node.selected
          ? "border-[var(--accent)] bg-[var(--accent-bg)]"
          : "border-[var(--border)] bg-[var(--surface)]"
      }`}
    >
      <Handle type="target" position={Position.Left} className="!bg-[var(--accent)]" />
      <p className="text-sm font-medium">{node.label}</p>
      <p className="mt-1 text-[11px] uppercase tracking-wide text-[var(--muted)]">{mappingLabel(node.status)}</p>
      <Handle type="source" position={Position.Right} className="!bg-[var(--accent)]" />
    </div>
  );
}

const nodeTypes = { entity: EntityNode };

function layout(graph: OntologyGraph): { nodes: Node[]; edges: Edge[] } {
  const incoming = new Map<string, number>();
  graph.nodes.forEach((item) => incoming.set(item.id, 0));
  graph.edges.forEach((edge) => incoming.set(edge.target, (incoming.get(edge.target) ?? 0) + 1));
  const layer = new Map<string, number>();
  const queue = graph.nodes.filter((item) => (incoming.get(item.id) ?? 0) === 0).map((item) => item.id);
  queue.forEach((id) => layer.set(id, 0));
  const remaining = new Map(incoming);
  while (queue.length) {
    const current = queue.shift()!;
    const currentLayer = layer.get(current) ?? 0;
    graph.edges
      .filter((edge) => edge.source === current)
      .forEach((edge) => {
        layer.set(edge.target, Math.max(layer.get(edge.target) ?? 0, currentLayer + 1));
        remaining.set(edge.target, (remaining.get(edge.target) ?? 1) - 1);
        if ((remaining.get(edge.target) ?? 0) <= 0 && !queue.includes(edge.target)) {
          queue.push(edge.target);
        }
      });
  }
  graph.nodes.forEach((item) => {
    if (!layer.has(item.id)) layer.set(item.id, 0);
  });
  const buckets = new Map<number, string[]>();
  graph.nodes.forEach((item) => {
    const index = layer.get(item.id) ?? 0;
    buckets.set(index, [...(buckets.get(index) ?? []), item.id]);
  });
  const nodes: Node[] = graph.nodes.map((item) => {
    const col = layer.get(item.id) ?? 0;
    const row = (buckets.get(col) ?? []).indexOf(item.id);
    return {
      id: item.id,
      type: "entity",
      position: { x: 40 + col * 240, y: 40 + row * 110 },
      data: { label: item.name, status: item.mapping_status, selected: false },
    };
  });
  const edges: Edge[] = graph.edges.map((item) => ({
    id: item.id,
    source: item.source,
    target: item.target,
    label: `${item.name} (${item.cardinality.replaceAll("_", "-")})`,
    markerEnd: { type: MarkerType.ArrowClosed, color: "var(--muted)" },
    style: {
      stroke: item.validation_status === "invalid" ? "var(--warn)" : "var(--muted)",
    },
    labelStyle: { fill: "var(--muted)", fontSize: 11 },
  }));
  return { nodes, edges };
}

export function OntologyGraphView({
  graph,
  selectedId,
  onSelect,
}: {
  graph: OntologyGraph;
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const laidOut = useMemo(() => layout(graph), [graph]);
  const [nodes, setNodes, onNodesChange] = useNodesState(laidOut.nodes);
  const [edges, setEdges, onEdgesChange] = useEdgesState(laidOut.edges);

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
    <div className="h-[520px] overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface-2)]">
      <ReactFlow
        nodes={nodes}
        edges={edges}
        onNodesChange={onNodesChange}
        onEdgesChange={onEdgesChange}
        nodeTypes={nodeTypes}
        onNodeClick={(_, node) => onSelect(node.id)}
        fitView
        proOptions={{ hideAttribution: true }}
        minZoom={0.4}
        maxZoom={1.6}
      >
        <Background gap={18} color="var(--border)" />
        <Controls showInteractive={false} />
      </ReactFlow>
    </div>
  );
}
