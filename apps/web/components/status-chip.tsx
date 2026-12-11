import { Badge } from "@/components/ui/badge";
import type { CapabilityState } from "@/lib/types";

const TONE: Record<string, "neutral" | "accent" | "warn" | "muted"> = {
  available: "accent",
  demo: "accent",
  historical: "neutral",
  unavailable: "warn",
  planned: "muted",
  live: "accent",
  local: "neutral",
  azure: "accent",
};

export function StatusChip({ label }: { label: string }) {
  const key = label.toLowerCase();
  return <Badge tone={TONE[key] ?? "muted"}>{label}</Badge>;
}

export function StateChip({ state }: { state: CapabilityState | string }) {
  return <StatusChip label={state} />;
}
