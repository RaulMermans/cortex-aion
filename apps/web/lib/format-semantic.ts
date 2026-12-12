import type { SemanticPropertyValue } from "@/lib/types";

export function formatProperty(item: SemanticPropertyValue, currency?: string | null): string {
  if (item.status === "unmapped") return "Unmapped";
  if (item.status === "unavailable") return "Unavailable";
  if (item.status === "null" || item.value === null || item.value === undefined) return "—";
  const raw = item.formatted ?? String(item.value);
  if (item.semantic_type === "currency_amount" && currency) {
    return `${currency} ${raw}`;
  }
  return raw;
}

export function currencyFromRecord(properties: SemanticPropertyValue[]): string | null {
  const code = properties.find((item) => item.semantic_type === "currency_code" && item.status === "ok");
  return code?.formatted ?? (code?.value != null ? String(code.value) : null);
}

export function readinessLabel(readiness: string): string {
  return readiness.replaceAll("_", " ");
}
