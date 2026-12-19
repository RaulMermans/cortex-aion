"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ChevronRight,
  Command,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  PanelRight,
  Sun,
} from "lucide-react";
import { useTheme } from "next-themes";
import { cn } from "@/lib/utils";
import { iconFor, NAV_GROUP_LABEL, workspaceHref } from "@/lib/modules";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { WorkspaceSwitcher } from "@/components/shell/workspace-switcher";
import { CommandPalette } from "@/components/shell/command-palette";
import { AgentPanel } from "@/components/agent/agent-panel";
import { ProductMark } from "@/components/shell/product-mark";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import type { WorkspaceModuleState } from "@/lib/types";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { resolvedTheme, setTheme } = useTheme();
  const { state, status } = useWorkspaceContext();
  const [collapsed, setCollapsed] = useState(false);

  useEffect(() => {
    const media = window.matchMedia("(max-width: 767px)");
    const apply = () => {
      if (media.matches) setCollapsed(true);
    };
    apply();
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, []);
  const [commandOpen, setCommandOpen] = useState(false);
  const [panelOpen, setPanelOpen] = useState(false);
  const [panelWidth, setPanelWidth] = useState(320);

  const workspace = state.kind === "ready" ? state.workspace : null;
  const groups = useMemo(() => {
    const items = workspace?.modules.filter((item) => item.enabled) ?? [];
    const order = ["workspace", "data", "agentic"] as const;
    return order
      .map((id) => ({
        id,
        label: NAV_GROUP_LABEL[id],
        items: items.filter((item) => item.navigation_group === id),
      }))
      .filter((group) => group.items.length > 0);
  }, [workspace]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setCommandOpen((value) => !value);
      }
      if (event.key === "Escape") setCommandOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const crumbs = breadcrumbs(
    pathname,
    workspace?.slug ?? "",
    workspace?.modules.filter((item) => item.enabled) ?? [],
  );
  const accent = workspace?.accent_color ?? "#0f766e";

  return (
    <div className="flex min-h-screen overflow-x-hidden bg-[var(--bg)] text-[var(--text)]" style={{ ["--accent" as string]: accent }}>
      <aside
        className={cn(
          "sticky top-0 flex h-screen shrink-0 flex-col border-r border-[var(--border)] bg-[var(--surface)]",
          collapsed ? "w-16" : "w-56",
        )}
      >
        <div className="flex h-12 items-center gap-2 border-b border-[var(--border)] px-3">
          <Link href="/" className="flex min-w-0 items-center gap-2" aria-label="Cortex Aion">
            <ProductMark size={collapsed ? 32 : 28} />
            {!collapsed ? (
              <span className="truncate text-[11px] font-semibold tracking-[0.18em]">CORTEX AION</span>
            ) : null}
          </Link>
        </div>
        <div className="px-2 py-2">
          <WorkspaceSwitcher collapsed={collapsed} />
        </div>
        <nav className="flex-1 overflow-y-auto px-2 pb-2" aria-label="Primary">
          {groups.map((group) => (
            <div key={group.id} className="mb-3">
              {!collapsed ? (
                <p className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-[var(--muted)]">
                  {group.label}
                </p>
              ) : null}
              <ul className="space-y-0.5">
                {group.items.map((item) => {
                  const href = workspace ? workspaceHref(workspace.slug, item.route) : "#";
                  const active = isActive(pathname, href, item.route);
                  const Icon = iconFor(item.icon);
                  return (
                    <li key={item.id}>
                      <Link
                        href={href}
                        title={item.display_name}
                        className={cn(
                          "flex items-center gap-2 rounded-md px-2 py-1.5 text-sm",
                          active
                            ? "bg-[var(--surface-2)] font-medium"
                            : "text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--text)]",
                          collapsed && "justify-center px-1",
                        )}
                      >
                        <Icon className="size-4 shrink-0" aria-hidden />
                        {!collapsed ? (
                          <>
                            <span className="flex-1 truncate">{item.display_name}</span>
                            {item.implementation_status !== "implemented" ? (
                              <span className="text-[10px] text-[var(--muted)]" aria-hidden>
                                soon
                              </span>
                            ) : null}
                          </>
                        ) : null}
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>
        <div className="border-t border-[var(--border)] p-2">
          <Button
            variant="ghost"
            className="w-full justify-center"
            onClick={() => setCollapsed((value) => !value)}
            aria-label={collapsed ? "Expand navigation" : "Collapse navigation"}
          >
            {collapsed ? <PanelLeftOpen className="size-4" /> : <PanelLeftClose className="size-4" />}
            {!collapsed ? <span>Collapse</span> : null}
          </Button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-10 flex h-12 items-center gap-3 border-b border-[var(--border)] bg-[var(--surface)] px-4">
          <nav aria-label="Breadcrumb" className="flex min-w-0 flex-1 items-center gap-1 text-sm">
            {workspace ? (
              <span className="hidden truncate text-[var(--muted)] sm:inline">{workspace.name}</span>
            ) : null}
            {workspace ? <ChevronRight className="hidden size-3.5 text-[var(--muted)] sm:block" /> : null}
            {crumbs.map((crumb, index) => (
              <span key={crumb.href} className="flex items-center gap-1">
                {index > 0 ? <ChevronRight className="size-3.5 text-[var(--muted)]" aria-hidden /> : null}
                <Link href={crumb.href} className="truncate hover:underline">
                  {crumb.label}
                </Link>
              </span>
            ))}
          </nav>
          <Badge tone="muted">{status?.environment ?? "local"}</Badge>
          <Button variant="ghost" onClick={() => setCommandOpen(true)} aria-label="Open command palette">
            <Command className="size-4" />
            <span className="hidden text-xs text-[var(--muted)] lg:inline">⌘K</span>
          </Button>
          <Button
            variant="ghost"
            aria-label="Toggle theme"
            onClick={() => setTheme(resolvedTheme === "dark" ? "light" : "dark")}
          >
            <Sun className="size-4 dark:hidden" />
            <Moon className="hidden size-4 dark:block" />
          </Button>
          <Button
            variant="ghost"
            aria-pressed={panelOpen}
            aria-label="Toggle Aion panel"
            onClick={() => setPanelOpen((value) => !value)}
          >
            <PanelRight className="size-4" />
          </Button>
        </header>
        <div className="flex min-h-0 flex-1">
          <main className="min-w-0 flex-1 overflow-auto px-5 py-4 md:px-6">{children}</main>
          {panelOpen && !pathname.includes("/agent") ? (
            <aside
              className="relative hidden shrink-0 border-l border-[var(--border)] bg-[var(--surface)] text-sm lg:flex lg:flex-col"
              style={{ width: panelWidth }}
              aria-label="Aion panel"
            >
              <button
                type="button"
                aria-label="Resize Aion panel"
                className="absolute inset-y-0 left-0 z-10 w-1 cursor-col-resize bg-transparent hover:bg-[var(--accent)]"
                onMouseDown={(event) => {
                  event.preventDefault();
                  const startX = event.clientX;
                  const startWidth = panelWidth;
                  function onMove(move: MouseEvent) {
                    setPanelWidth(Math.min(480, Math.max(280, startWidth - (move.clientX - startX))));
                  }
                  function onUp() {
                    window.removeEventListener("mousemove", onMove);
                    window.removeEventListener("mouseup", onUp);
                  }
                  window.addEventListener("mousemove", onMove);
                  window.addEventListener("mouseup", onUp);
                }}
              />
              <div className="min-h-0 flex-1 overflow-hidden p-3">
                <AgentPanel />
              </div>
            </aside>
          ) : null}
        </div>
      </div>
      <CommandPalette open={commandOpen} onOpenChange={setCommandOpen} />
    </div>
  );
}

function isActive(pathname: string, href: string, route: string) {
  if (route === "overview") {
    return pathname === href || pathname.endsWith("/overview");
  }
  return pathname === href || pathname.startsWith(`${href}/`);
}

function breadcrumbs(pathname: string, slug: string, modules: WorkspaceModuleState[]) {
  if (pathname.includes("/settings/workspaces")) {
    return [
      { href: workspaceHref(slug, "settings"), label: "Settings" },
      { href: workspaceHref(slug, "settings/workspaces"), label: "Workspaces" },
    ];
  }
  const route = pathname.replace(new RegExp(`^/w/${slug}/?`), "") || "overview";
  const entry = modules.find((item) => item.route === route || route.startsWith(`${item.route}/`));
  if (entry?.route === "customers") {
    const parts = route.split("/").filter(Boolean);
    const crumbs = [{ href: workspaceHref(slug, "customers"), label: entry.display_name }];
    if (parts[1]) crumbs.push({ href: workspaceHref(slug, `customers/${parts[1]}`), label: decodeURIComponent(parts[1]) });
    if (parts[2]) crumbs.push({ href: pathname, label: decodeURIComponent(parts.slice(2).join("/")) });
    return crumbs;
  }
  if (entry) return [{ href: workspaceHref(slug, entry.route), label: entry.display_name }];
  return [{ href: pathname, label: route || "Overview" }];
}
