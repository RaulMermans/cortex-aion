"use client";

import { useEffect, useId, useRef, useState, type KeyboardEvent, type PointerEvent, type ReactNode } from "react";
import { numeric, ticks, toKeys, toSeries, type Grain, type Series } from "@/lib/chart-data";
import { formatChange, formatCompact, formatHeadline, formatKey, formatPercent } from "@/lib/intelligence";
import type { ChartType, Comparison, Drivers, SeriesAnomaly, SeriesPoint } from "@/lib/types";
import { cn } from "@/lib/utils";

export type PointRef = { key: string; split: string | null };
type Units = { unit?: string | null; currency?: string | null };

function useWidth() {
  const ref = useRef<HTMLDivElement>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    if (!ref.current) return;
    const observer = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)));
    observer.observe(ref.current);
    return () => observer.disconnect();
  }, []);
  return [ref, width] as const;
}

function Empty({ children }: { children: ReactNode }) {
  return <p className="py-6 text-sm text-[var(--muted)]">{children}</p>;
}

function Tooltip({ left, width, children }: { left: number; width: number; children: ReactNode }) {
  const flip = left > width / 2;
  return (
    <div
      className="pointer-events-none absolute top-0 z-10 max-w-64 rounded-[var(--radius)] border border-[var(--border)] bg-[var(--surface-2)] px-2.5 py-2 text-xs shadow-[var(--shadow)]"
      style={flip ? { right: width - left + 10 } : { left: left + 10 }}
    >
      {children}
    </div>
  );
}

function Legend({ series, hidden, toggle }: { series: Series[]; hidden: Set<string>; toggle: (name: string) => void }) {
  if (series.length < 2) return null;
  return (
    <div className="mb-2 flex flex-wrap gap-x-3 gap-y-1" role="group" aria-label="Show or hide groups">
      {series.map((item) => (
        <button
          key={item.name}
          type="button"
          aria-pressed={!hidden.has(item.name ?? "")}
          onClick={() => toggle(item.name ?? "")}
          className={cn("flex min-h-6 items-center gap-1.5 text-xs", hidden.has(item.name ?? "") && "text-[var(--muted)] line-through")}
        >
          <span className="size-2.5 rounded-sm" style={{ background: item.color, opacity: hidden.has(item.name ?? "") ? 0.3 : 1 }} aria-hidden />
          {item.name}
        </button>
      ))}
    </div>
  );
}

function useHidden() {
  const [hidden, setHidden] = useState<Set<string>>(new Set());
  const toggle = (name: string) =>
    setHidden((current) => {
      const next = new Set(current);
      if (!next.delete(name)) next.add(name);
      return next;
    });
  return [hidden, toggle] as const;
}

/** Lines or bars along an axis of days, weeks, months or categories. */
export function PlotChart({
  points,
  grain,
  kind = "line",
  previous = [],
  average = [],
  averageLabel,
  anomalies = [],
  partial = [],
  selected,
  onSelect,
  onZoom,
  height = 260,
  label,
  unit,
  currency,
}: Units & {
  points: SeriesPoint[];
  grain: Grain;
  kind?: "line" | "bar" | "bar_stacked";
  previous?: SeriesPoint[];
  average?: { key: string; value: number }[];
  averageLabel?: string;
  anomalies?: SeriesAnomaly[];
  partial?: string[];
  selected?: PointRef | null;
  onSelect?: (point: PointRef) => void;
  onZoom?: (from: string, to: string) => void;
  height?: number;
  label: string;
}) {
  const [ref, width] = useWidth();
  const [hidden, toggle] = useHidden();
  const [active, setActive] = useState<number | null>(null);
  const [drag, setDrag] = useState<number | null>(null);
  const hint = useId();
  const all = toSeries(points);
  const series = all.filter((item) => !hidden.has(item.name ?? ""));
  const keys = toKeys(points, grain);
  const single = all.length === 1;
  const stacked = kind === "bar_stacked";
  const ghost = single && kind === "line" ? alignPrevious(keys, previous, grain) : [];
  const means = new Map(average.map((item) => [item.key, item.value]));

  const totals = keys.map((key) => {
    const values = series.map((item) => numeric(item.values.get(key))).filter((item): item is number => item != null);
    return stacked ? [values.filter((v) => v > 0).reduce((a, b) => a + b, 0), values.filter((v) => v < 0).reduce((a, b) => a + b, 0)] : values;
  });
  const values = [...totals.flat(), ...ghost.filter((item): item is number => item != null), ...means.values()];
  if (!points.some((item) => item.value != null)) return <Empty>No values to draw for this selection.</Empty>;
  if (kind === "line" && keys.length < 2) return <Empty>One value only. A line needs at least two.</Empty>;

  const scale = values.length ? ticks(values, kind !== "line") : [0, 1];
  const [low, high] = [scale[0], scale[scale.length - 1]];
  const left = Math.max(...scale.map((item) => formatCompact(item, unit, currency).length)) * 6.6 + 12;
  const bottom = grain ? 24 : 40;
  const inner = Math.max(width - left - 10, 1);
  const bandWidth = inner / Math.max(keys.length, 1);
  const x = (index: number) => left + bandWidth * (index + 0.5);
  const y = (value: number) => 10 + ((high - value) / (high - low)) * (height - bottom - 10);
  const barWidth = Math.max(1, Math.min(24, stacked || single ? bandWidth - 2 : bandWidth * 0.8));
  const labelEvery = Math.max(1, Math.ceil((grain ? 58 : 84) / bandWidth));

  const pick = (event: PointerEvent) => {
    const box = event.currentTarget.getBoundingClientRect();
    return Math.max(0, Math.min(keys.length - 1, Math.floor((event.clientX - box.left - left) / bandWidth)));
  };
  const nearest = (index: number, clientY?: number, top = 0): PointRef | null => {
    const here = series.filter((item) => numeric(item.values.get(keys[index])) != null);
    if (!here.length) return null;
    if (clientY === undefined || here.length === 1 || stacked) return { key: keys[index], split: here[0].name };
    const at = clientY - top;
    const best = here.reduce((a, b) =>
      Math.abs(y(numeric(b.values.get(keys[index]))!) - at) < Math.abs(y(numeric(a.values.get(keys[index]))!) - at) ? b : a,
    );
    return { key: keys[index], split: best.name };
  };
  const onKey = (event: KeyboardEvent) => {
    if (event.key === "ArrowRight" || event.key === "ArrowLeft") {
      event.preventDefault();
      const step = event.key === "ArrowRight" ? 1 : -1;
      setActive((current) => Math.max(0, Math.min(keys.length - 1, current === null ? (step > 0 ? 0 : keys.length - 1) : current + step)));
    } else if ((event.key === "Enter" || event.key === " ") && active !== null && onSelect) {
      event.preventDefault();
      const point = nearest(active);
      if (point) onSelect(point);
    } else if (event.key === "Escape") setActive(null);
  };
  const faint = keys.some((key) => partial.includes(key));
  const odd = new Map(anomalies.map((item) => [`${item.key}|${item.split ?? ""}`, item]));

  return (
    <div>
      <Legend series={all} hidden={hidden} toggle={toggle} />
      <div ref={ref} className="relative" style={{ height }}>
        {width > 0 ? (
          <svg
            width={width}
            height={height}
            role="application"
            aria-label={label}
            aria-describedby={hint}
            tabIndex={0}
            className={cn("block touch-pan-y select-none", onSelect && "cursor-pointer")}
            onKeyDown={onKey}
            onBlur={() => setActive(null)}
            onPointerMove={(event) => setActive(pick(event))}
            onPointerLeave={() => {
              setActive(null);
              setDrag(null);
            }}
            onPointerDown={(event) => event.pointerType === "mouse" && onZoom && setDrag(pick(event))}
            onPointerUp={(event) => {
              const index = pick(event);
              const start = drag;
              setDrag(null);
              if (start !== null && Math.abs(index - start) >= 2 && onZoom) {
                onZoom(keys[Math.min(start, index)], keys[Math.max(start, index)]);
                return;
              }
              const point = nearest(index, event.clientY, event.currentTarget.getBoundingClientRect().top);
              if (point) onSelect?.(point);
            }}
          >
            {scale.map((item) => (
              <g key={item}>
                <line x1={left} x2={width - 10} y1={y(item)} y2={y(item)} stroke={item === 0 ? "var(--border)" : "var(--grid)"} />
                <text x={left - 8} y={y(item) + 3.5} textAnchor="end" fontSize="11" fill="var(--muted)" className="tabular-nums">
                  {formatCompact(item, unit, currency)}
                </text>
              </g>
            ))}
            {keys.map((key, index) =>
              index % labelEvery === 0 && (index === 0 || x(index) < width - 24) ? (
                <text key={key} x={x(index)} y={height - bottom + 16} textAnchor={index === 0 && grain ? "start" : "middle"} fontSize="11" fill="var(--muted)">
                  {clip(formatKey(key), grain ? 12 : Math.max(6, Math.floor((bandWidth * labelEvery) / 6.4)))}
                </text>
              ) : null,
            )}
            {drag !== null && active !== null ? (
              <rect x={Math.min(x(drag), x(active))} width={Math.abs(x(active) - x(drag))} y={10} height={height - bottom - 10} fill="var(--accent)" opacity="0.14" />
            ) : null}
            {ghost.length ? <path d={path(ghost, x, y)} fill="none" stroke="var(--series-other)" strokeWidth="1.5" strokeDasharray="4 3" /> : null}
            {kind === "line"
              ? series.map((item) => {
                  const line = { fill: "none", stroke: item.color, strokeWidth: 2, strokeLinejoin: "round" as const };
                  const drawn = keys.map((key) => numeric(item.values.get(key)));
                  return (
                    <g key={item.name}>
                      {/* An incomplete week or month is not a fall in the value, so its part of the line is broken and faint. */}
                      {faint ? <path d={path(drawn, x, y)} {...line} strokeDasharray="3 4" opacity="0.5" /> : null}
                      <path d={path(drawn.map((value, index) => (partial.includes(keys[index]) ? null : value)), x, y)} {...line} />
                    </g>
                  );
                })
              : keys.map((key, index) => {
                  let up = 0;
                  let down = 0;
                  const shown = series.filter((item) => numeric(item.values.get(key)));
                  return shown.map((item, order) => {
                    const value = numeric(item.values.get(key))!;
                    const base = stacked ? (value > 0 ? up : down) : 0;
                    if (value > 0) up = base + value;
                    else down = base + value;
                    const top = Math.min(y(base), y(base + value));
                    const size = Math.max(1, Math.abs(y(base) - y(base + value)) - (stacked && order > 0 ? 2 : 0));
                    const at = stacked || single ? x(index) - barWidth / 2 : x(index) - barWidth / 2 + (barWidth / shown.length) * order;
                    const dim = selected && selected.key !== key;
                    return (
                      <rect
                        key={item.name}
                        x={at}
                        y={top}
                        width={stacked || single ? barWidth : Math.max(1, barWidth / shown.length - 1)}
                        height={size}
                        rx={Math.min(3, barWidth / 3)}
                        fill={item.color}
                        opacity={partial.includes(key) ? 0.45 : dim ? 0.5 : 1}
                      />
                    );
                  });
                })}
            {means.size ? (
              <path d={path(keys.map((key) => means.get(key) ?? null), x, y)} fill="none" stroke="var(--text)" strokeWidth="1.5" opacity="0.65" />
            ) : null}
            {series.flatMap((item) =>
              keys.map((key, index) => {
                const value = numeric(item.values.get(key));
                const mark = odd.get(`${key}|${item.name ?? ""}`);
                const chosen = selected?.key === key && (selected.split ?? null) === item.name;
                const alone = kind === "line" && value != null && numeric(item.values.get(keys[index - 1])) == null && numeric(item.values.get(keys[index + 1])) == null;
                if (value == null || (!mark && !chosen && !alone) || (kind !== "line" && !mark)) return null;
                const at = stacked ? y(0) : y(value);
                return mark ? (
                  <circle key={`${item.name}${key}`} cx={x(index)} cy={at} r={chosen ? 6 : 4.5} fill="var(--surface)" stroke="var(--text)" strokeWidth="2" />
                ) : (
                  <circle key={`${item.name}${key}`} cx={x(index)} cy={at} r={chosen ? 5.5 : 3} fill={item.color} stroke="var(--surface)" strokeWidth="2" />
                );
              }),
            )}
            {active !== null ? <line x1={x(active)} x2={x(active)} y1={10} y2={height - bottom} stroke="var(--muted)" strokeDasharray="2 2" /> : null}
          </svg>
        ) : null}
        {active !== null && keys[active] ? (
          <Tooltip left={x(active)} width={width}>
            <p className="font-medium">
              {formatKey(keys[active], true)}
              {partial.includes(keys[active]) ? " (incomplete)" : ""}
            </p>
            {series.every((item) => numeric(item.values.get(keys[active])) == null) ? <p className="mt-1 text-[var(--muted)]">No records</p> : null}
            {series.map((item) => {
              const value = numeric(item.values.get(keys[active]));
              if (value == null) return null;
              const mark = odd.get(`${keys[active]}|${item.name ?? ""}`);
              return (
                <div key={item.name}>
                  <Row color={item.color} name={item.name ?? "Value"} value={formatHeadline(value, unit, currency)} />
                  {mark ? <p className="text-[var(--muted)]">Unusual. About {formatHeadline(mark.expected, unit, currency)} expected.</p> : null}
                </div>
              );
            })}
            {ghost[active] != null ? <Row color="var(--series-other)" name="Earlier period" value={formatHeadline(ghost[active], unit, currency)} /> : null}
            {means.has(keys[active]) ? <Row color="var(--text)" name={averageLabel ?? "Moving average"} value={formatHeadline(means.get(keys[active])!, unit, currency)} /> : null}
          </Tooltip>
        ) : null}
        <p id={hint} className="sr-only" aria-live="polite">
          {active === null
            ? "Use the left and right arrow keys to read values. The table view lists all of them."
            : `${formatKey(keys[active], true)}: ${series.map((item) => `${item.name ?? ""} ${formatHeadline(numeric(item.values.get(keys[active])), unit, currency)}`).join(", ")}`}
        </p>
      </div>
      {ghost.length || means.size || anomalies.length || faint ? (

        <p className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs text-[var(--muted)]">
          {ghost.length ? <Key dash color="var(--series-other)" text="Earlier period" /> : null}
          {means.size ? <Key color="var(--text)" text={averageLabel ?? "Moving average"} /> : null}
          {anomalies.length ? (
            <span className="flex items-center gap-1.5">
              <span className="size-2.5 rounded-full border-2 border-[var(--text)]" aria-hidden /> Unusual value
            </span>
          ) : null}
          {faint ? <span>Faint: days are missing, so the {grain ?? "group"} is not complete</span> : null}
        </p>
      ) : null}
    </div>
  );
}

function Key({ color, text, dash = false }: { color: string; text: string; dash?: boolean }) {
  return (
    <span className="flex items-center gap-1.5">
      <span className="w-4 border-t-2" style={{ borderColor: color, borderStyle: dash ? "dashed" : "solid" }} aria-hidden /> {text}
    </span>
  );
}

function Row({ color, name, value }: { color: string; name: string; value: string }) {
  return (
    <p className="mt-1 flex items-center gap-1.5">
      <span className="size-2 shrink-0 rounded-sm" style={{ background: color }} aria-hidden />
      <span className="min-w-0 flex-1 truncate text-[var(--muted)]">{name}</span>
      <span className="tabular-nums">{value}</span>
    </p>
  );
}

function clip(text: string, length: number) {
  return text.length > length ? `${text.slice(0, length - 1)}…` : text;
}

function path(values: (number | null)[], x: (index: number) => number, y: (value: number) => number) {
  let open = false;
  return values
    .map((value, index) => {
      if (value == null) {
        open = false;
        return "";
      }
      const move = open ? "L" : "M";
      open = true;
      return `${move}${x(index).toFixed(1)},${y(value).toFixed(1)}`;
    })
    .join("");
}

/** The earlier period is drawn day against day (or bucket against bucket), counted from its own start. */
function alignPrevious(keys: string[], previous: SeriesPoint[], grain: Grain): (number | null)[] {
  if (!previous.length) return [];
  const earlier = toKeys(previous, grain);
  const values = new Map(previous.map((item) => [item.key, numeric(item)]));
  return keys.map((_, index) => values.get(earlier[index]) ?? null);
}

export function Sparkline({ points, grain, width = 120, height = 32 }: { points: SeriesPoint[]; grain: Grain; width?: number; height?: number }) {
  const keys = toKeys(points, grain);
  const byKey = new Map(points.map((item) => [item.key, numeric(item)]));
  const values = keys.map((key) => byKey.get(key) ?? null);
  const known = values.filter((item): item is number => item != null);
  if (known.length < 3) return null;
  const [low, high] = [Math.min(...known), Math.max(...known)];
  const x = (index: number) => 2 + (index / (keys.length - 1)) * (width - 6);
  const y = (value: number) => 3 + ((high - value) / (high - low || 1)) * (height - 6);
  const last = values.length - 1;
  return (
    <svg viewBox={`0 0 ${width} ${height}`} width="100%" height={height} preserveAspectRatio="none" aria-hidden>
      <path d={path(values, x, y)} fill="none" stroke="var(--muted)" strokeWidth="1.5" vectorEffect="non-scaling-stroke" />
      {values[last] != null ? <circle cx={x(last)} cy={y(values[last]!)} r="2" fill="var(--accent)" /> : null}
    </svg>
  );
}

/** Ranked groups. With a comparison, a tick marks the earlier value and the change is written out. */
export function RankedBars({
  points,
  drivers,
  selected,
  onSelect,
  unit,
  currency,
  limit,
}: Units & { points: SeriesPoint[]; drivers?: Drivers | null; selected?: PointRef | null; onSelect?: (point: PointRef) => void; limit?: number }) {
  const usable = points.filter((item) => item.value != null).sort((a, b) => Number(b.value) - Number(a.value));
  if (!usable.length) return <Empty>No values to draw for this selection.</Empty>;
  const earlier = new Map(drivers?.status === "ok" ? drivers.groups.map((item) => [item.key, item]) : []);
  const compared = Array.from(earlier.values()).some((item) => item.previous != null);
  const max = Math.max(...usable.map((item) => Math.abs(Number(item.value))), ...Array.from(earlier.values()).map((item) => Math.abs(Number(item.previous ?? 0))), 1e-9);
  const shown = usable.slice(0, limit);
  return (
    <div>
      <ul className="space-y-1">
        {shown.map((item) => {
          const before = earlier.get(item.key);
          const change = before?.change != null ? Number(before.change) : null;
          const chosen = selected?.key === item.key;
          const body = (
            <>
              <span className="flex items-baseline gap-3 text-[13px]">
                <span className="min-w-0 flex-1 truncate" title={item.label}>
                  {item.label}
                </span>
                <span className="shrink-0 tabular-nums">{formatHeadline(item.value, unit, currency)}</span>
                {compared ? (
                  <span className="w-16 shrink-0 text-right text-xs text-[var(--muted)] tabular-nums">
                    {change == null ? "new" : formatChange(change, unit, currency)}
                  </span>
                ) : null}
              </span>
              <span className="relative mt-1 block h-2 bg-[var(--surface-3)]">
                <span
                  className="absolute inset-y-0 left-0 rounded-r-[4px] bg-[var(--series-1)]"
                  style={{ width: `${(Math.abs(Number(item.value)) / max) * 100}%`, opacity: selected && !chosen ? 0.5 : 1 }}
                />
                {before?.previous != null ? (
                  <span
                    className="absolute -inset-y-0.5 w-0.5 bg-[var(--text)]"
                    style={{ left: `calc(${(Math.abs(Number(before.previous)) / max) * 100}% - 1px)` }}
                    aria-hidden
                  />
                ) : null}
              </span>
              {before?.previous != null ? <span className="sr-only">Earlier period {formatHeadline(before.previous, unit, currency)}</span> : null}
            </>
          );
          return (
            <li key={item.key}>
              {onSelect ? (
                <button
                  type="button"
                  aria-pressed={chosen}
                  className={cn("block w-full rounded px-1.5 py-1.5 text-left hover:bg-[var(--surface-2)]", chosen && "bg-[var(--surface-2)]")}
                  onClick={() => onSelect({ key: item.key, split: null })}
                >
                  {body}
                </button>
              ) : (
                <div className="px-1.5 py-1.5">{body}</div>
              )}
            </li>
          );
        })}
      </ul>
      {compared || shown.length < usable.length ? (
        <p className="mt-2 px-1.5 text-xs text-[var(--muted)]">
          {compared ? "The vertical mark is the earlier period." : null}
          {shown.length < usable.length ? ` Showing ${shown.length} of ${usable.length} groups.` : null}
        </p>
      ) : null}
    </div>
  );
}

export function Heatmap({
  points,
  grain,
  selected,
  onSelect,
  unit,
  currency,
}: Units & { points: SeriesPoint[]; grain: Grain; selected?: PointRef | null; onSelect?: (point: PointRef) => void }) {
  const rows = toSeries(points);
  const keys = toKeys(points, grain);
  const known = points.map(numeric).filter((item): item is number => item != null);
  if (!known.length) return <Empty>No values to draw for this selection.</Empty>;
  const [low, high] = [Math.min(...known), Math.max(...known)];
  const shade = (value: number) => 12 + ((value - low) / (high - low || 1)) * 88;
  const every = Math.max(1, Math.ceil(keys.length / 12));
  return (
    <div>
      {/* Positioned, so the hidden column names scroll with the table instead of widening the page. */}
      <div className="relative overflow-x-auto pb-1">
        <table className="w-full border-separate border-spacing-0.5 text-xs">
          <thead>
            <tr>
              <th scope="col" className="sr-only">
                Group
              </th>
              {keys.map((key, index) => (
                <th key={key} scope="col" className="max-w-0 overflow-visible text-left font-normal whitespace-nowrap text-[var(--muted)]">
                  {index % every === 0 ? formatKey(key) : <span className="sr-only">{formatKey(key)}</span>}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.name}>
                <th scope="row" className="w-40 max-w-40 truncate pr-2 text-left font-normal" title={row.name ?? undefined}>
                  {row.name}
                </th>
                {keys.map((key) => {
                  const value = numeric(row.values.get(key));
                  const text = `${row.name}, ${formatKey(key, true)}: ${value == null ? "no records" : formatHeadline(value, unit, currency)}`;
                  const chosen = selected?.key === key && selected.split === row.name;
                  return (
                    <td key={key} className="p-0">
                      <button
                        type="button"
                        title={text}
                        aria-label={text}
                        aria-pressed={chosen}
                        disabled={value == null || !onSelect}
                        onClick={() => onSelect?.({ key, split: row.name })}
                        className={cn("block h-7 w-full min-w-3 rounded-[2px]", value == null && "border border-dashed border-[var(--border)]", chosen && "outline-2 outline-[var(--text)]")}
                        style={value == null ? undefined : { background: `color-mix(in oklab, var(--series-1) ${shade(value)}%, var(--surface-2))` }}
                      />
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="mt-2 flex items-center gap-2 text-xs text-[var(--muted)]">
        {formatCompact(low, unit, currency)}
        <span className="h-2 w-28 rounded-sm" style={{ background: "linear-gradient(to right, color-mix(in oklab, var(--series-1) 12%, var(--surface-2)), var(--series-1))" }} aria-hidden />
        {formatCompact(high, unit, currency)}
        <span>Dashed cells have no records.</span>
      </p>
    </div>
  );
}

export function Histogram({ bins, median, unit, currency, height = 200 }: Units & { bins: { from: number; to: number; count: number }[]; median?: number | null; height?: number }) {
  const [ref, width] = useWidth();
  const [active, setActive] = useState<number | null>(null);
  if (!bins.length) return <Empty>There are not enough values for a distribution.</Empty>;
  const scale = ticks(bins.map((item) => item.count), true, 3).filter(Number.isInteger);
  const high = scale[scale.length - 1];
  const left = 30;
  const step = Math.max(width - left - 8, 1) / bins.length;
  const y = (value: number) => 8 + ((high - value) / high) * (height - 34);
  const [first, last] = [bins[0].from, bins[bins.length - 1].to];
  const every = Math.max(1, Math.ceil(64 / step));
  return (
    <div ref={ref} className="relative" style={{ height }}>
      {width > 0 ? (
        <svg width={width} height={height} role="img" aria-label={`Distribution in ${bins.length} ranges. ${bins.map((item) => `${formatCompact(item.from, unit, currency)} to ${formatCompact(item.to, unit, currency)}: ${item.count}`).join("; ")}`}>
          {scale.map((item) => (
            <g key={item}>
              <line x1={left} x2={width - 8} y1={y(item)} y2={y(item)} stroke={item ? "var(--grid)" : "var(--border)"} />
              <text x={left - 6} y={y(item) + 3.5} textAnchor="end" fontSize="11" fill="var(--muted)">
                {item}
              </text>
            </g>
          ))}
          {bins.map((item, index) => (
            <g key={item.from} onPointerEnter={() => setActive(index)} onPointerLeave={() => setActive(null)}>
              <rect x={left + step * index} width={step} y={8} height={height - 34} fill="transparent" />
              <rect x={left + step * index + 1} width={Math.max(1, step - 2)} y={y(item.count)} height={y(0) - y(item.count)} rx="2" fill="var(--series-1)" opacity={active === null || active === index ? 1 : 0.6} />
              {index % every === 0 ? (
                <text x={left + step * index} y={height - 8} fontSize="11" fill="var(--muted)">
                  {formatCompact(item.from, unit, currency)}
                </text>
              ) : null}
            </g>
          ))}
          {median != null && last > first ? (
            <line x1={left + ((median - first) / (last - first)) * step * bins.length} x2={left + ((median - first) / (last - first)) * step * bins.length} y1={8} y2={y(0)} stroke="var(--text)" strokeWidth="1.5" strokeDasharray="4 3" />
          ) : null}
        </svg>
      ) : null}
      {active !== null ? (
        <Tooltip left={left + step * (active + 0.5)} width={width}>
          {formatHeadline(bins[active].from, unit, currency)} to {formatHeadline(bins[active].to, unit, currency)}
          <p className="text-[var(--muted)]">{bins[active].count === 1 ? "1 value" : `${bins[active].count} values`}</p>
        </Tooltip>
      ) : null}
    </div>
  );
}

export function Scatter({ points, xName, yName, xUnits, yUnits, height = 300 }: {
  points: { key: string; label: string; x: number; y: number }[];
  xName: string;
  yName: string;
  xUnits: Units;
  yUnits: Units;
  height?: number;
}) {
  const [ref, width] = useWidth();
  const [active, setActive] = useState<number | null>(null);
  if (points.length < 2) return <Empty>There are not enough matching pairs to draw.</Empty>;
  const across = ticks(points.map((item) => item.x), false);
  const up = ticks(points.map((item) => item.y), false);
  const left = Math.max(...up.map((item) => formatCompact(item, yUnits.unit, yUnits.currency).length)) * 6.6 + 12;
  const x = (value: number) => left + ((value - across[0]) / (across[across.length - 1] - across[0])) * (width - left - 20);
  const y = (value: number) => 24 + ((up[up.length - 1] - value) / (up[up.length - 1] - up[0])) * (height - 70);
  return (
    <div
      ref={ref}
      className="relative"
      style={{ height }}
      onPointerLeave={() => setActive(null)}
      onPointerMove={(event) => {
        const box = event.currentTarget.getBoundingClientRect();
        const distance = (item: { x: number; y: number }) => Math.hypot(x(item.x) - (event.clientX - box.left), y(item.y) - (event.clientY - box.top));
        const best = points.reduce((a, item, index) => (distance(item) < distance(points[a]) ? index : a), 0);
        setActive(distance(points[best]) < 24 ? best : null);
      }}
    >
      {width > 0 ? (
        <svg width={width} height={height} role="img" aria-label={`${points.length} pairs of ${xName} and ${yName}`}>
          <text x={0} y={12} fontSize="11" fill="var(--muted)">{yName}</text>
          <text x={width - 20} y={height - 4} fontSize="11" textAnchor="end" fill="var(--muted)">{xName}</text>
          {up.map((item) => (
            <g key={item}>
              <line x1={left} x2={width - 20} y1={y(item)} y2={y(item)} stroke="var(--grid)" />
              <text x={left - 8} y={y(item) + 3.5} textAnchor="end" fontSize="11" fill="var(--muted)">{formatCompact(item, yUnits.unit, yUnits.currency)}</text>
            </g>
          ))}
          {across.filter((_, index) => width > 460 || index % 2 === 0).map((item) => (
            <text key={item} x={x(item)} y={height - 28} textAnchor="middle" fontSize="11" fill="var(--muted)">{formatCompact(item, xUnits.unit, xUnits.currency)}</text>
          ))}
          {points.map((item, index) => (
            <circle key={item.key} cx={x(item.x)} cy={y(item.y)} r={active === index ? 6 : 4} fill="var(--series-1)" fillOpacity={active === index ? 1 : 0.75} stroke="var(--surface)" strokeWidth="1" />
          ))}
        </svg>
      ) : null}
      {active !== null ? (
        <Tooltip left={x(points[active].x)} width={width}>
          <p className="font-medium">{formatKey(points[active].key, true)}</p>
          <p className="mt-1 text-[var(--muted)]">{xName}: {formatHeadline(points[active].x, xUnits.unit, xUnits.currency)}</p>
          <p className="text-[var(--muted)]">{yName}: {formatHeadline(points[active].y, yUnits.unit, yUnits.currency)}</p>
        </Tooltip>
      ) : null}
    </div>
  );
}

export function ResultTable({ points, onSelect, unit, currency }: Units & { points: SeriesPoint[]; onSelect?: (point: PointRef) => void }) {
  if (!points.length) return <Empty>No groups in this result.</Empty>;
  const split = points.some((item) => item.split);
  return (
    <div className="max-h-96 overflow-auto rounded-[var(--radius)] border border-[var(--border)]">
      <table className="w-full text-left text-sm">
        <thead className="sticky top-0 bg-[var(--surface-2)] text-xs text-[var(--muted)]">
          <tr>
            <th scope="col" className="px-3 py-2 font-medium">Group</th>
            {split ? <th scope="col" className="px-3 py-2 font-medium">Split</th> : null}
            <th scope="col" className="px-3 py-2 text-right font-medium">Value</th>
            <th scope="col" className="px-3 py-2 text-right font-medium">Records</th>
          </tr>
        </thead>
        <tbody>
          {points.map((item) => (
            <tr key={`${item.key}|${item.split}`} className="border-t border-[var(--border)]">
              <td className="px-3 py-1.5">
                {onSelect ? (
                  <button type="button" className="text-left hover:text-[var(--accent)] hover:underline" onClick={() => onSelect({ key: item.key, split: item.split })}>
                    {item.label}
                  </button>
                ) : (
                  item.label
                )}
              </td>
              {split ? <td className="px-3 py-1.5">{item.split}</td> : null}
              <td className="px-3 py-1.5 text-right tabular-nums">
                {item.value == null ? "—" : new Intl.NumberFormat("en-GB", { maximumFractionDigits: 4 }).format(Number(item.value))}
                {item.value != null && (currency || unit) ? <span className="text-[var(--muted)]"> {currency || unit}</span> : null}
              </td>
              <td className="px-3 py-1.5 text-right text-[var(--muted)] tabular-nums">{item.matching_row_count}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Difference to the earlier period. No colour for good or bad: the metric does not say which direction is wanted. */
export function Delta({ comparison, unit, className }: { comparison: Comparison; unit?: string | null; className?: string }) {
  const share = comparison.change_pct;
  if (share == null) return null;
  return (
    <span className={cn("tabular-nums", className)}>
      <span aria-hidden>{share > 0 ? "▲" : share < 0 ? "▼" : "="}</span> {unit === "%" ? formatChange(Number(comparison.change), unit) : formatPercent(share)}
    </span>
  );
}

export function ChartView({ type, ...props }: Parameters<typeof PlotChart>[0] & { type: ChartType; drivers?: Drivers | null }) {
  const { points, grain, unit, currency, selected, onSelect } = props;
  if (type === "table") return <ResultTable points={points} onSelect={onSelect} unit={unit} currency={currency} />;
  if (type === "heatmap") return <Heatmap points={points} grain={grain} selected={selected} onSelect={onSelect} unit={unit} currency={currency} />;
  if (type === "bar_horizontal") return <RankedBars points={points} drivers={props.drivers} selected={selected} onSelect={onSelect} unit={unit} currency={currency} />;
  if (type === "kpi") return null;
  return <PlotChart {...props} kind={type} />;
}
