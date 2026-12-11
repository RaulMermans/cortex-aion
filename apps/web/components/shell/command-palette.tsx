"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Search } from "lucide-react";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { workspaceHref } from "@/lib/modules";
import { cn } from "@/lib/utils";

export function CommandPalette({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const router = useRouter();
  const { state, workspaces, switchTo } = useWorkspaceContext();
  const [query, setQuery] = useState("");
  const workspace = state.kind === "ready" ? state.workspace : null;

  useEffect(() => {
    if (!open) setQuery("");
  }, [open]);

  const results = useMemo(() => {
    const navItems = workspace?.modules.filter((item) => item.enabled) ?? [];
    const q = query.trim().toLowerCase();
    const modules = q
      ? navItems.filter((item) => item.display_name.toLowerCase().includes(q))
      : navItems;
    const spaces = q
      ? workspaces.filter((item) => item.name.toLowerCase().includes(q) || item.slug.includes(q))
      : [];
    return { modules, spaces };
  }, [query, workspace, workspaces]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-start justify-center bg-black/40 p-4 pt-[15vh]"
      role="dialog"
      aria-modal="true"
      aria-label="Command palette"
      onClick={() => onOpenChange(false)}
    >
      <div
        className="w-full max-w-lg overflow-hidden rounded-lg border border-[var(--border)] bg-[var(--surface)] shadow-xl"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="flex items-center gap-2 border-b border-[var(--border)] px-3 py-2">
          <Search className="size-4 text-[var(--muted)]" aria-hidden />
          <input
            autoFocus
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Go to a module or workspace…"
            className="w-full bg-transparent py-1.5 text-sm outline-none placeholder:text-[var(--muted)]"
            aria-label="Search navigation"
          />
          <kbd className="hidden rounded border border-[var(--border)] px-1.5 py-0.5 text-[10px] text-[var(--muted)] sm:inline">
            ESC
          </kbd>
        </div>
        <ul className="max-h-72 overflow-auto p-1">
          {results.modules.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                className={cn(
                  "flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm hover:bg-[var(--surface-2)]",
                )}
                onClick={() => {
                  if (workspace) router.push(workspaceHref(workspace.slug, item.route));
                  onOpenChange(false);
                }}
              >
                <span>{item.display_name}</span>
                {item.implementation_status !== "implemented" ? (
                  <span className="text-[11px] uppercase tracking-wide text-[var(--muted)]">Planned</span>
                ) : null}
              </button>
            </li>
          ))}
          {results.spaces.map((item) => (
            <li key={item.id}>
              <button
                type="button"
                className="flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm hover:bg-[var(--surface-2)]"
                onClick={() => {
                  void switchTo(item, "overview");
                  onOpenChange(false);
                }}
              >
                <span>Switch to {item.name}</span>
                <span className="text-[11px] text-[var(--muted)]">{item.slug}</span>
              </button>
            </li>
          ))}
          {results.modules.length === 0 && results.spaces.length === 0 ? (
            <li className="px-3 py-6 text-center text-sm text-[var(--muted)]">No matching places</li>
          ) : null}
        </ul>
      </div>
    </div>
  );
}
