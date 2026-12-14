import type { ReactNode } from "react";

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex flex-1 flex-col items-start justify-center gap-2 py-10">
      <p className="text-sm font-medium">{title}</p>
      <p className="max-w-md text-sm text-[var(--muted)]">{description}</p>
      {action}
    </div>
  );
}
