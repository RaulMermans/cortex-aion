"use client";

import { useMemo, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { ChevronsUpDown, Plus, Search, Settings2 } from "lucide-react";
import { cn } from "@/lib/utils";
import { workspaceHref } from "@/lib/modules";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { CreateWorkspaceDialog } from "@/components/workspaces/create-workspace-dialog";
import { Badge } from "@/components/ui/badge";

export function WorkspaceSwitcher({ collapsed }: { collapsed: boolean }) {
  const pathname = usePathname();
  const router = useRouter();
  const { state, workspaces, switchTo, reload, demo } = useWorkspaceContext();
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [creating, setCreating] = useState(false);
  const current = state.kind === "ready" ? state.workspace : null;

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    const active = workspaces.filter((item) => item.status === "active");
    if (!q) return active;
    return active.filter(
      (item) =>
        item.name.toLowerCase().includes(q) ||
        item.slug.toLowerCase().includes(q) ||
        item.industry.toLowerCase().includes(q),
    );
  }, [query, workspaces]);

  const currentRoute = pathname.replace(/^\/w\/[^/]+\//, "") || "overview";

  return (
    <div className="relative">
      <button
        type="button"
        aria-haspopup="listbox"
        aria-expanded={open}
        aria-label={current ? `Workspace ${current.name} ${current.kind}` : "Workspace selector"}
        onClick={() => setOpen((value) => !value)}
        className={cn(
          "flex w-full items-center gap-2 rounded-md border border-[var(--border)] bg-[var(--surface-2)] px-2 py-1.5 text-left text-sm hover:bg-[var(--surface-3)]",
          collapsed && "justify-center px-1",
        )}
      >
        <span
          aria-hidden
          className="flex size-6 shrink-0 items-center justify-center rounded text-[10px] font-semibold"
          style={{
            background: "color-mix(in srgb, var(--workspace-accent) 24%, var(--surface-2))",
          }}
        >
          {current?.short_label ?? current?.name.slice(0, 1) ?? "W"}
        </span>
        {!collapsed ? (
          <>
            <span className="min-w-0 flex-1">
              <span className="block truncate font-medium">{current?.name ?? "Select workspace"}</span>
              <span className="block truncate text-[11px] text-[var(--muted)]">
                {current ? current.kind : "Loading"}
              </span>
            </span>
            <ChevronsUpDown className="size-3.5 text-[var(--muted)]" aria-hidden />
          </>
        ) : null}
      </button>
      {open ? (
        <div className="absolute z-20 mt-1 w-[min(20rem,calc(100vw-2rem))] rounded-md border border-[var(--border)] bg-[var(--surface)] p-1 shadow-lg">
          <div className="flex items-center gap-2 px-2 py-1.5">
            <Search className="size-3.5 text-[var(--muted)]" />
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search workspaces"
              className="w-full bg-transparent text-sm outline-none placeholder:text-[var(--muted)]"
              aria-label="Search workspaces"
            />
          </div>
          <ul role="listbox" className="max-h-64 overflow-auto">
            {filtered.map((workspace) => (
              <li key={workspace.id}>
                <button
                  type="button"
                  role="option"
                  aria-selected={workspace.id === current?.id}
                  onClick={() => {
                    setOpen(false);
                    if (workspace.id !== current?.id) void switchTo(workspace, currentRoute);
                  }}
                  className="flex w-full flex-col rounded px-2 py-2 text-left text-sm hover:bg-[var(--surface-2)]"
                >
                  <span className="flex items-center justify-between gap-2">
                    <span className="flex min-w-0 items-center gap-2">
                      <span
                        className="size-1.5 shrink-0 rounded-full"
                        style={{ background: workspace.accent_color }}
                        aria-hidden
                      />
                      <span className="truncate font-medium">{workspace.name}</span>
                    </span>
                    {workspace.kind === "synthetic" ? <Badge tone="muted">synthetic</Badge> : null}
                  </span>
                  <span className="text-[11px] leading-4 text-[var(--muted)]">
                    {workspace.industry} · {workspace.slug}
                  </span>
                </button>
              </li>
            ))}
            {filtered.length === 0 ? (
              <li className="px-2 py-3 text-sm text-[var(--muted)]">No matching workspaces</li>
            ) : null}
          </ul>
          {demo ? null : <div className="mt-1 border-t border-[var(--border)] pt-1">
            <button
              type="button"
              className="flex w-full items-center gap-2 rounded px-2 py-2 text-sm hover:bg-[var(--surface-2)]"
              onClick={() => {
                setOpen(false);
                setCreating(true);
              }}
            >
              <Plus className="size-4" />
              Create workspace
            </button>
            {current ? (
              <button
                type="button"
                className="flex w-full items-center gap-2 rounded px-2 py-2 text-sm hover:bg-[var(--surface-2)]"
                onClick={() => {
                  setOpen(false);
                  router.push(workspaceHref(current.slug, "settings/workspaces"));
                }}
              >
                <Settings2 className="size-4" />
                Manage workspaces
              </button>
            ) : null}
          </div>}
        </div>
      ) : null}
      <CreateWorkspaceDialog open={creating} onOpenChange={setCreating} onCreated={reload} />
    </div>
  );
}
