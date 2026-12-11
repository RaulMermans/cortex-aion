import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function Badge({
  children,
  tone = "neutral",
  className,
}: {
  children: ReactNode;
  tone?: "neutral" | "accent" | "warn" | "muted";
  className?: string;
}) {
  const tones = {
    neutral: "border-[var(--border)] text-[var(--text)] bg-[var(--surface-2)]",
    accent: "border-[var(--accent-border)] text-[var(--accent)] bg-[var(--accent-bg)]",
    warn: "border-[var(--warn-border)] text-[var(--warn)] bg-[var(--warn-bg)]",
    muted: "border-[var(--border)] text-[var(--muted)] bg-transparent",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center rounded border px-1.5 py-0.5 text-[11px] font-medium uppercase tracking-wide",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}
