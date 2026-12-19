import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function Alert({
  children,
  tone = "warn",
}: {
  children: ReactNode;
  tone?: "warn" | "danger" | "muted";
}) {
  const tones = {
    warn: "border-[var(--warn-border)] bg-[var(--warn-bg)] text-[var(--text)]",
    danger: "border-[var(--danger-border)] bg-[var(--danger-bg)] text-[var(--text)]",
    muted: "border-[var(--border)] bg-[var(--surface)] text-[var(--muted)]",
  };
  return (
    <p role="alert" className={cn("rounded-[var(--radius)] border px-3 py-2 text-sm", tones[tone])}>
      {children}
    </p>
  );
}
