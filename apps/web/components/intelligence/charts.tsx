"use client";

import type { SeriesPoint } from "@/lib/types";

const FILL = "var(--accent)";
const MUTED = "var(--muted)";

export function BarChart({
  points,
  horizontal = false,
  onSelect,
}: {
  points: SeriesPoint[];
  horizontal?: boolean;
  onSelect?: (point: SeriesPoint) => void;
}) {
  const usable = points.filter((item) => item.value != null);
  const max = Math.max(...usable.map((item) => Math.abs(Number(item.value))), 1);
  if (!usable.length) {
    return <p className="text-sm text-[var(--muted)]">No chartable values.</p>;
  }
  if (horizontal) {
    return (
      <ul className="space-y-2">
        {usable.map((item) => (
          <li key={item.key}>
            <button
              type="button"
              className="block w-full text-left"
              onClick={() => onSelect?.(item)}
            >
              <div className="mb-1 flex justify-between text-xs">
                <span>{item.label}</span>
                <span className="tabular-nums">{item.value}</span>
              </div>
              <div className="h-2 rounded-full bg-[var(--surface-3)]">
                <div
                  className="h-2 rounded-full bg-[var(--accent)]"
                  style={{ width: `${(Math.abs(Number(item.value)) / max) * 100}%` }}
                />
              </div>
            </button>
          </li>
        ))}
      </ul>
    );
  }
  const width = Math.max(usable.length * 48, 240);
  const height = 180;
  const barWidth = Math.min(32, width / usable.length - 8);
  return (
    <svg role="img" aria-label="Bar chart" viewBox={`0 0 ${width} ${height}`} className="w-full max-h-56">
      {usable.map((item, index) => {
        const value = Math.abs(Number(item.value));
        const barHeight = (value / max) * (height - 36);
        const x = index * (width / usable.length) + 8;
        const y = height - 24 - barHeight;
        return (
          <g key={item.key} onClick={() => onSelect?.(item)} className="cursor-pointer">
            <title>{`${item.label}: ${item.value}`}</title>
            <rect x={x} y={y} width={barWidth} height={barHeight} fill={FILL} rx="2" />
            <text x={x + barWidth / 2} y={height - 8} textAnchor="middle" fontSize="9" fill={MUTED}>
              {item.label.length > 8 ? `${item.label.slice(0, 7)}…` : item.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}

export function LineChart({ points }: { points: SeriesPoint[] }) {
  const usable = points.filter((item) => item.value != null);
  if (usable.length < 2) {
    return <p className="text-sm text-[var(--muted)]">A line chart needs at least two time buckets.</p>;
  }
  const width = 480;
  const height = 180;
  const max = Math.max(...usable.map((item) => Number(item.value)), 1);
  const min = Math.min(...usable.map((item) => Number(item.value)), 0);
  const span = max - min || 1;
  const coords = usable.map((item, index) => {
    const x = 16 + (index / (usable.length - 1)) * (width - 32);
    const y = 16 + ((max - Number(item.value)) / span) * (height - 40);
    return { x, y, item };
  });
  const path = coords.map((point, index) => `${index === 0 ? "M" : "L"}${point.x},${point.y}`).join(" ");
  return (
    <svg role="img" aria-label="Line chart" viewBox={`0 0 ${width} ${height}`} className="w-full max-h-56">
      <path d={path} fill="none" stroke={FILL} strokeWidth="2" />
      {coords.map((point) => (
        <g key={point.item.key}>
          <title>{`${point.item.label}: ${point.item.value}`}</title>
          <circle cx={point.x} cy={point.y} r="3" fill={FILL} />
        </g>
      ))}
    </svg>
  );
}

export function ResultTable({
  points,
  onSelect,
}: {
  points: SeriesPoint[];
  onSelect?: (point: SeriesPoint) => void;
}) {
  if (!points.length) return <p className="text-sm text-[var(--muted)]">No grouped rows.</p>;
  return (
    <div className="overflow-x-auto rounded-md border border-[var(--border)]">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-[var(--border)] text-[11px] uppercase tracking-[0.12em] text-[var(--muted)]">
            <th className="px-3 py-2">Group</th>
            <th className="px-3 py-2">Value</th>
            <th className="px-3 py-2">Records</th>
          </tr>
        </thead>
        <tbody>
          {points.map((item) => (
            <tr key={item.key} className="border-t border-[var(--border)]">
              <td className="px-3 py-2">
                {onSelect ? (
                  <button type="button" className="text-[var(--accent)] hover:underline" onClick={() => onSelect(item)}>
                    {item.label}
                  </button>
                ) : (
                  item.label
                )}
              </td>
              <td className="px-3 py-2 tabular-nums">{item.value ?? "—"}</td>
              <td className="px-3 py-2 tabular-nums">{item.matching_row_count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
