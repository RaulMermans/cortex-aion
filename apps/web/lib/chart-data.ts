import type { ChartType, SeriesPoint } from "@/lib/types";

export const OTHER = "Other";
const SERIES = ["--series-1", "--series-2", "--series-3", "--series-4", "--series-5", "--series-6"];

export type Grain = "day" | "week" | "month" | null;
export type Series = { name: string | null; color: string; values: Map<string, SeriesPoint> };

/** One series per split, in alphabetical order so a colour stays with its group when values change. */
export function toSeries(points: SeriesPoint[]): Series[] {
  const names = Array.from(new Set(points.map((item) => item.split ?? null)));
  names.sort((a, b) => (a === OTHER ? 1 : b === OTHER ? -1 : String(a).localeCompare(String(b))));
  return names.map((name, index) => ({
    name,
    color: `var(${name === OTHER ? "--series-other" : SERIES[index % SERIES.length]})`,
    values: new Map(points.filter((item) => (item.split ?? null) === name).map((item) => [item.key, item])),
  }));
}

/** The x positions. Days without records keep their place, so a gap looks like a gap. */
export function toKeys(points: SeriesPoint[], grain: Grain): string[] {
  const keys = Array.from(new Set(points.map((item) => item.key)));
  if (!grain) return keys;
  keys.sort();
  if (grain !== "day" || keys.length < 2) return keys;
  const all: string[] = [];
  const end = Date.parse(keys[keys.length - 1]);
  for (let at = Date.parse(keys[0]); at <= end && all.length < 800; at += 86_400_000) all.push(new Date(at).toISOString().slice(0, 10));
  return all;
}

export function numeric(point: SeriesPoint | undefined): number | null {
  return point?.value == null ? null : Number(point.value);
}

/** Round axis values that cover the data. Bars must start at zero; lines may not. */
export function ticks(values: number[], fromZero: boolean, count = 4): number[] {
  let low = Math.min(...values);
  let high = Math.max(...values);
  if (fromZero || (low > 0 && low < high * 0.4)) low = Math.min(low, 0);
  if (fromZero) high = Math.max(high, 0);
  if (low === high) high = low + (Math.abs(low) || 1);
  const rough = (high - low) / count;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 2.5, 5, 10].map((item) => item * power).find((item) => item >= rough) ?? 10 * power;
  const result: number[] = [];
  for (let at = Math.floor(low / step) * step; at < high + step * 0.999; at += step) result.push(Number(at.toPrecision(12)));
  return result;
}

/** Only the charts that can show this shape of result. */
export function chartChoices(grain: Grain, grouped: boolean, split: boolean, additive: boolean): ChartType[] {
  if (!grain && !grouped) return ["kpi", "table"];
  if (split) return [...(grain ? (["line"] as const) : []), ...(additive ? (["bar_stacked"] as const) : []), "heatmap", "table"];
  return grain ? ["line", "bar", "table"] : ["bar_horizontal", "bar", "table"];
}

export const CHART_NAME: Record<ChartType, string> = {
  kpi: "Number",
  line: "Line",
  bar: "Bars",
  bar_horizontal: "Ranked bars",
  bar_stacked: "Stacked bars",
  heatmap: "Heatmap",
  table: "Table",
};
