"use client";

import type { ExecutionEvent } from "@/lib/types";

export function ExecutionTimeline({ events }: { events: ExecutionEvent[] }) {
  if (!events.length) {
    return <p className="text-sm text-[var(--muted)]">No execution events were recorded.</p>;
  }
  return (
    <ol className="space-y-2">
      {events.map((event) => (
        <li key={event.id} className="rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-3 py-2 text-sm">
          <div className="flex items-center justify-between gap-2">
            <span className="font-medium">{event.event_type.replaceAll("_", " ")}</span>
            <span className="text-[11px] uppercase tracking-wide text-[var(--muted)]">{event.status}</span>
          </div>
          {event.tool_name ? <p className="mt-1 text-xs text-[var(--muted)]">Tool: {event.tool_name}</p> : null}
          {event.metadata && Object.keys(event.metadata).length ? (
            <pre className="mt-2 overflow-auto text-[11px] text-[var(--muted)]">
              {JSON.stringify(event.metadata, null, 2)}
            </pre>
          ) : null}
        </li>
      ))}
    </ol>
  );
}
