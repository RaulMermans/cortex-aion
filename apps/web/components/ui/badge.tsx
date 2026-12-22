import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export type BadgeTone = "neutral" | "accent" | "warn" | "muted" | "success" | "danger";

export function Badge({
  children,
  tone = "neutral",
  className,
}: {
  children: ReactNode;
  tone?: BadgeTone;
  className?: string;
}) {
  const tones: Record<BadgeTone, string> = {
    neutral: "border-[var(--border)] text-[var(--text)] bg-[var(--surface-2)]",
    accent: "border-[var(--accent-border)] text-[var(--accent)] bg-[var(--accent-bg)]",
    warn: "border-[var(--warn-border)] text-[var(--warn)] bg-[var(--warn-bg)]",
    muted: "border-[var(--border)] text-[var(--muted)] bg-transparent",
    success: "border-[var(--success-border)] text-[var(--success)] bg-[var(--success-bg)]",
    danger: "border-[var(--danger-border)] text-[var(--danger)] bg-[var(--danger-bg)]",
  };
  return (
    <span
      className={cn(
        "inline-flex items-center whitespace-nowrap rounded border px-1.5 py-0.5 text-[11px] font-medium tracking-wide",
        tones[tone],
        className,
      )}
    >
      {children}
    </span>
  );
}
