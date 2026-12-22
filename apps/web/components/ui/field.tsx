import type { SelectHTMLAttributes } from "react";
import { cn } from "@/lib/utils";

/** A labelled select for toolbars. The label is always visible. */
export function SelectField({
  label,
  className,
  children,
  ...props
}: SelectHTMLAttributes<HTMLSelectElement> & { label: string }) {
  return (
    <label className={cn("block min-w-0 text-xs text-[var(--muted)]", className)}>
      {label}
      <select
        aria-label={label}
        className="mt-1 block h-8 w-full min-w-0 truncate rounded-[var(--radius)] border border-[var(--border)] bg-[var(--surface-2)] px-2 text-[13px] text-[var(--text)] disabled:opacity-50"
        {...props}
      >
        {children}
      </select>
    </label>
  );
}
