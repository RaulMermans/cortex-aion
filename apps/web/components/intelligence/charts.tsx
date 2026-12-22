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
            <button type="button" className="block w-full text-left" disabled={!onSelect} onClick={() => onSelect?.(item)}>
              <div className="mb-1 flex justify-between gap-3 text-xs">
                <span className="min-w-0 truncate" title={item.label}>
                  {item.label}
                </span>
                <span className="shrink-0 tabular-nums">{item.value}</span>
              </div>
              <div className="h-1.5 rounded-full bg-[var(--surface-3)]">
                <div
                  className="h-1.5 rounded-full bg-[var(--accent)]"
                  style={{ width: `${(Math.abs(Number(item.value)) / max) * 100}%` }}
                />
              </div>
            </button>
          </li>
        ))}
      </ul>
    );
  }
  const width = Math.max(usable.length * 56, 280);
  const height = 200;
  const plotBottom = height - 52;
  const barWidth = Math.min(28, width / usable.length - 10);
  return (
    <svg role="img" aria-label="Bar chart" viewBox={`0 0 ${width} ${height}`} className="w-full max-h-64">
      {usable.map((item, index) => {
        const value = Math.abs(Number(item.value));
        const barHeight = (value / max) * (plotBottom - 12);
        const x = index * (width / usable.length) + 8;
        const y = plotBottom - barHeight;
        const label = item.label.length > 14 ? `${item.label.slice(0, 13)}…` : item.label;
        return (
          <g key={item.key} onClick={() => onSelect?.(item)} className={onSelect ? "cursor-pointer" : undefined}>
            <title>{`${item.label}: ${item.value}`}</title>
            <rect x={x} y={y} width={barWidth} height={barHeight} fill={FILL} rx="2" />
            <text
              x={x + barWidth / 2}
              y={plotBottom + 12}
              textAnchor="end"
              fontSize="10"
              fill={MUTED}
              transform={`rotate(-32 ${x + barWidth / 2} ${plotBottom + 12})`}
            >
              {label}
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
  const width = 560;
  const height = 200;
  const max = Math.max(...usable.map((item) => Number(item.value)), 1);
  const min = Math.min(...usable.map((item) => Number(item.value)), 0);
  const span = max - min || 1;
  const coords = usable.map((item, index) => {
    const x = 40 + (index / (usable.length - 1)) * (width - 56);
    const y = 16 + ((max - Number(item.value)) / span) * (height - 48);
    return { x, y, item };
  });
  const path = coords.map((point, index) => `${index === 0 ? "M" : "L"}${point.x},${point.y}`).join(" ");
  const ticks = [max, min];
  return (
    <svg role="img" aria-label="Line chart" viewBox={`0 0 ${width} ${height}`} className="w-full max-h-64">
      {ticks.map((tick) => {
        const y = 16 + ((max - tick) / span) * (height - 48);
        return (
          <g key={String(tick)}>
            <line x1={40} x2={width - 16} y1={y} y2={y} stroke="var(--border)" strokeWidth="1" />
            <text x={36} y={y + 3} textAnchor="end" fontSize="10" fill={MUTED}>
              {tick}
            </text>
          </g>
        );
      })}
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
    <div className="overflow-x-auto rounded-[var(--radius)] border border-[var(--border)]">
      <table className="w-full text-left text-sm">
        <thead>
          <tr className="border-b border-[var(--border)] text-[11px] tracking-wide text-[var(--muted)]">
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
