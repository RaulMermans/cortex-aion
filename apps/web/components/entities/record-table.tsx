"use client";

import { useRouter } from "next/navigation";
import type { EntityPropertyDescriptor, SemanticRecord } from "@/lib/types";
import { currencyFromRecord, formatProperty } from "@/lib/format-semantic";
import { recordHref } from "@/lib/entities";
import { cn } from "@/lib/utils";

export function RecordTable({
  workspaceSlug,
  entitySlug,
  records,
  columns,
  selectedId,
}: {
  workspaceSlug: string;
  entitySlug: string;
  records: SemanticRecord[];
  columns: EntityPropertyDescriptor[];
  selectedId?: string;
}) {
  const router = useRouter();
  if (records.length === 0) {
    return <p className="px-3 py-10 text-sm text-[var(--muted)]">No matching records.</p>;
  }
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[640px] border-collapse text-left text-sm">
        <thead className="border-b border-[var(--border)] text-[11px] uppercase tracking-wide text-[var(--muted)]">
          <tr>
            {columns.map((column) => (
              <th key={column.id} className="px-3 py-2 font-medium">
                {column.name}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {records.map((record, index) => {
            const currency = currencyFromRecord(record.properties);
            const href =
              record.navigable && record.record_identity
                ? recordHref(workspaceSlug, entitySlug, record.record_identity)
                : null;
            return (
              <tr
                key={record.record_identity ?? `row-${index}`}
                className={cn(
                  "border-b border-[var(--border)]",
                  href && "cursor-pointer hover:bg-[var(--surface-2)]",
                  selectedId === record.record_identity && "bg-[var(--accent-bg)]",
                  !record.navigable && "text-[var(--muted)]",
                )}
                onClick={() => {
                  if (href) router.push(href);
                }}
              >
                {columns.map((column) => {
                  const value = record.properties.find((item) => item.property_id === column.id);
                  const content = value ? formatProperty(value, currency) : "—";
                  return (
                    <td key={column.id} className="max-w-[16rem] truncate px-3 py-2">
                      {href && column.id === columns[0]?.id ? (
                        <a
                          href={href}
                          className="font-medium hover:underline"
                          onClick={(event) => event.stopPropagation()}
                        >
                          {content}
                        </a>
                      ) : (
                        content
                      )}
                    </td>
                  );
                })}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
