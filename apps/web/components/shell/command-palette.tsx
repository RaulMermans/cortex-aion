"use client";

import { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { Search } from "lucide-react";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { workspaceHref } from "@/lib/modules";
import { searchWorkspaceObjects } from "@/lib/entities";
import { Dialog } from "@/components/ui/dialog";
import { cn } from "@/lib/utils";
import type { ObjectSearchHit } from "@/lib/types";

export function CommandPalette({
  open,
  onOpenChange,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const router = useRouter();
  const { state, workspaces, switchTo, demo } = useWorkspaceContext();
  const [query, setQuery] = useState("");
  const [hits, setHits] = useState<ObjectSearchHit[]>([]);
  const workspace = state.kind === "ready" ? state.workspace : null;

  useEffect(() => {
    if (!open) {
      setQuery("");
      setHits([]);
    }
  }, [open]);

  useEffect(() => {
    if (!open || !workspace || query.trim().length < 2) {
      setHits([]);
      return;
    }
    const handle = window.setTimeout(() => {
      searchWorkspaceObjects(workspace.id, query.trim())
        .then((payload) => setHits(payload.hits))
        .catch(() => setHits([]));
    }, 250);
    return () => window.clearTimeout(handle);
  }, [open, query, workspace]);

  const results = useMemo(() => {
    const navItems = workspace?.modules.filter((item) => item.enabled && !(demo && item.id === "settings")) ?? [];
    const q = query.trim().toLowerCase();
    const modules = q
      ? navItems.filter((item) => item.display_name.toLowerCase().includes(q))
      : navItems;
    const pages =
      navItems.some((item) => item.id === "intelligence") && (!q || "executive report".includes(q))
        ? [{ id: "report", display_name: "Executive report", route: "intelligence/report", implementation_status: "implemented" }]
        : [];
    const spaces = q
      ? workspaces.filter((item) => item.id !== workspace?.id && (item.name.toLowerCase().includes(q) || item.slug.includes(q)))
      : [];
    return { modules: [...modules, ...pages], spaces };
  }, [demo, query, workspace, workspaces]);

  if (!open) return null;

  return (
    <Dialog label="Command palette" onClose={() => onOpenChange(false)} className="mt-[15vh]">
        <div className="flex items-center gap-2 border-b border-[var(--border)] px-3 py-2">
          <Search className="size-4 text-[var(--muted)]" aria-hidden />
          <input
            autoFocus
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="Search modules, workspaces or records…"
            className="w-full bg-transparent py-1.5 text-sm outline-none placeholder:text-[var(--muted)]"
            aria-label="Search navigation"
          />
          <kbd className="hidden rounded border border-[var(--border)] px-1.5 py-0.5 text-[10px] text-[var(--muted)] sm:inline">
            ESC
          </kbd>
        </div>
        <ul className="max-h-72 overflow-auto p-1">
          {hits.map((item) => (
            <li key={`${item.entity_slug}-${item.record_identity}`}>
              <button
                type="button"
                className="flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm hover:bg-[var(--surface-2)]"
                onClick={() => {
                  router.push(item.href);
                  onOpenChange(false);
                }}
              >
                <span>
                  {item.display_label}
                  <span className="ml-2 text-[11px] text-[var(--muted)]">{item.entity_name}</span>
                </span>
                <span className="text-[11px] text-[var(--muted)]">{item.record_identity}</span>
              </button>
            </li>
          ))}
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
                  <span className="text-[11px] text-[var(--muted)]">soon</span>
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
          {results.modules.length === 0 && results.spaces.length === 0 && hits.length === 0 ? (
            <li className="px-3 py-6 text-center text-sm text-[var(--muted)]">No matching places</li>
          ) : null}
        </ul>
    </Dialog>
  );
}
