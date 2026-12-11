"use client";

import { useState } from "react";
import { ChevronsUpDown } from "lucide-react";
import { cn } from "@/lib/utils";

const WORKSPACES = [
  {
    id: "nyc311",
    title: "NYC 311",
    detail: "Public operations · investigation available",
    enabled: true,
  },
  {
    id: "retailsur",
    title: "RetailSur",
    detail: "Historical lakehouse · not connected to this API",
    enabled: false,
  },
];

export function WorkspaceSwitcher({ collapsed }: { collapsed: boolean }) {
  const [open, setOpen] = useState(false);
  const current = WORKSPACES[0];

  return (
    <div className="relative">
      <button
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
        className={cn(
          "flex w-full items-center gap-2 rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-left text-sm hover:bg-[var(--surface-3)]",
          collapsed && "justify-center px-1",
        )}
      >
        <span className="flex size-6 shrink-0 items-center justify-center rounded bg-[var(--accent-bg)] text-[10px] font-semibold text-[var(--accent)]">
          N
        </span>
        {!collapsed ? (
          <>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-medium">{current.title}</span>
              <span className="block truncate text-[11px] text-[var(--muted)]">Read-only catalog</span>
            </span>
            <ChevronsUpDown className="size-3.5 text-[var(--muted)]" aria-hidden />
          </>
        ) : null}
      </button>
      {open ? (
        <ul
          role="listbox"
          className="absolute z-20 mt-1 w-[min(18rem,calc(100vw-2rem))] rounded-md border border-[var(--border)] bg-[var(--surface)] p-1 shadow-lg"
        >
          {WORKSPACES.map((workspace) => (
            <li key={workspace.id}>
              <button
                type="button"
                role="option"
                aria-selected={workspace.id === current.id}
                disabled={!workspace.enabled}
                onClick={() => setOpen(false)}
                className="flex w-full flex-col rounded px-2 py-2 text-left text-sm enabled:hover:bg-[var(--surface-2)] disabled:opacity-60"
              >
                <span className="font-medium">{workspace.title}</span>
                <span className="text-[11px] leading-4 text-[var(--muted)]">{workspace.detail}</span>
              </button>
            </li>
          ))}
          <li className="px-2 py-2 text-[11px] text-[var(--muted)]">
            Persistent workspace creation is Sprint 02.
          </li>
        </ul>
      ) : null}
    </div>
  );
}
