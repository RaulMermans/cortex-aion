import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export function DataTable({
  columns,
  children,
  empty,
}: {
  columns: string[];
  children: ReactNode;
  empty?: ReactNode;
}) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm">
        <thead className="text-[11px] font-medium uppercase tracking-[0.08em] text-[var(--muted)]">
          <tr>
            {columns.map((column) => (
              <th key={column} className="whitespace-nowrap py-2 pr-4 font-medium">
                {column}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-[var(--border)]">{children}</tbody>
      </table>
      {empty}
    </div>
  );
}

export function DataRow({
  children,
  onClick,
  selected,
}: {
  children: ReactNode;
  onClick?: () => void;
  selected?: boolean;
}) {
  return (
    <tr
      className={cn(
        onClick && "cursor-pointer hover:bg-[var(--surface-2)]",
        selected && "bg-[var(--surface-2)]",
      )}
      onClick={onClick}
    >
      {children}
    </tr>
  );
}
