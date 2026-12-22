import { fetchJson, sendJson } from "@/lib/api";
import { formatChange, formatHeadline, formatPercent, formatRange, modeLabel } from "@/lib/intelligence";

export const DEMO_SLUG = "horizon-hospitality";

export type DemoSession = { changed: boolean; changes_left: number; idle_minutes: number };

export function fetchDemoSession() {
  return fetchJson<DemoSession>("/api/v1/demo");
}

export async function resetDemo() {
  await sendJson("/api/v1/demo/reset", "POST", {});
  // Report outlines and other drafts live in this browser only.
  for (const key of Object.keys(window.localStorage)) if (key.startsWith("cortex")) window.localStorage.removeItem(key);
}

type Evidence = Record<string, unknown>;

/** Everything here comes from the server's own calculation; this only arranges it. */
export function factsFrom(evidence: Evidence[]): { name: string; value: string }[] {
  return evidence.flatMap((item) => {
    // Stored evidence has a title and its captured figures; a selection is a fresh calculation.
    if (item.kind !== "analytical_metric" || item.title) {
      const captured = item.captured as Evidence | undefined;
      const value = captured?.value ?? (captured?.row_count != null ? `${captured.row_count} rows` : null) ??
        (captured?.failed_count != null ? `${captured.failed_count} of ${captured.result_count} checks failed` : null) ??
        captured?.severity ?? item.status;
      return [{ name: String(item.title ?? item.name ?? item.display_label ?? item.kind), value: captured?.unit && value != null && Number.isFinite(Number(value)) ? formatHeadline(Number(value), captured?.unit as string, captured?.currency as string) : describe(value) }];
    }
    const unit = item.unit as string | null;
    const period = item.period as { date_from?: string; date_to?: string } | undefined;
    const comparison = item.comparison as { status?: string; previous_value?: number; change?: number; change_pct?: number } | undefined;
    const point = item.selected_point as { label: string; value: number | null } | undefined;
    const money = (value: unknown) => formatHeadline(value as number, unit, unit && /^[A-Z]{3}$/.test(unit) ? unit : null);
    return [
      ...(point ? [{ name: `Selected: ${point.label}`, value: money(point.value) }] : []),
      { name: String(item.metric_name), value: item.value == null ? String(item.status) : money(item.value) },
      ...(period?.date_from ? [{ name: "Period", value: formatRange(period.date_from, period.date_to) }] : []),
      ...(comparison?.status === "ok"
        ? [{ name: "Earlier period", value: money(comparison.previous_value) }, { name: "Change", value: unit === "%" ? formatChange(comparison.change ?? 0, unit) : comparison.change_pct == null ? "Earlier value is zero" : formatPercent(comparison.change_pct) }]
        : []),
      { name: "Source", value: modeLabel(String(item.data_kind)) },
    ];
  });
}

function describe(value: unknown): string {
  if (value == null) return "Reference only";
  if (typeof value !== "object") return String(value);
  const { value: number, denominator, unit } = value as Evidence;
  return number == null ? "Recorded" : `${number}${denominator != null ? ` of ${denominator}` : ""}${unit ? ` ${unit}` : ""}`;
}
