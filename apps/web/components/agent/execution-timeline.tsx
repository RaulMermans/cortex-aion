"use client";

import type { ExecutionEvent } from "@/lib/types";

export function ExecutionTimeline({ events, defaultOpen = false }: { events: ExecutionEvent[]; defaultOpen?: boolean }) {
  if (!events.length) {
    return <p className="text-sm text-[var(--muted)]">No execution events were recorded.</p>;
  }
  return (
    <details className="group" open={defaultOpen}>
      <summary className="cursor-pointer list-none text-sm text-[var(--muted)] marker:content-none">
        <span className="underline-offset-2 group-open:text-[var(--text)]">Execution ({events.length})</span>
      </summary>
      <ol className="mt-2 space-y-1 border-l border-[var(--border)] pl-3">
        {events.map((event) => (
          <li key={event.id} className="py-1 text-sm">
            <div className="flex items-baseline justify-between gap-2">
              <span>{event.event_type.replaceAll("_", " ")}</span>
              <span className="text-[11px] text-[var(--muted)]">{event.status}</span>
            </div>
            {event.tool_name ? <p className="text-xs text-[var(--muted)]">{event.tool_name}</p> : null}
          </li>
        ))}
      </ol>
    </details>
  );
}
