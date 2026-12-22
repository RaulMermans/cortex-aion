"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronRight, Command, Menu, Moon, PanelLeftClose, PanelLeftOpen, PanelRight, Sun, X } from "lucide-react";
import { useTheme } from "next-themes";
import { cn } from "@/lib/utils";
import { iconFor, NAV_GROUP_LABEL, workspaceHref } from "@/lib/modules";
import { useWorkspaceContext } from "@/lib/workspace-context";
import { WorkspaceSwitcher } from "@/components/shell/workspace-switcher";
import { CommandPalette } from "@/components/shell/command-palette";
import { useAgentScreen } from "@/lib/agent-screen";
import { AgentPanel } from "@/components/agent/agent-panel";
import { DemoAion } from "@/components/demo/demo-aion";
import { DemoBar } from "@/components/demo/demo-bar";
import { ProductMark, ProductWordmark } from "@/components/shell/product-mark";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import type { WorkspaceModuleState } from "@/lib/types";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { resolvedTheme, setTheme } = useTheme();
  const { state, status, demo } = useWorkspaceContext();
  const [collapsed, setCollapsed] = useState(false);
  const [desktop, setDesktop] = useState(true);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const { panelOpen, setPanelOpen } = useAgentScreen();
  const [panelWidth, setPanelWidth] = useState(340);

  useEffect(() => {
    const media = window.matchMedia("(min-width: 768px)");
    const apply = () => {
      const isDesktop = media.matches;
      setDesktop((wasDesktop) => {
        if (wasDesktop && !isDesktop) setCollapsed(true);
        if (!wasDesktop && isDesktop) setCollapsed(false);
        return isDesktop;
      });
      if (!isDesktop) setMobileOpen(false);
    };
    apply();
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, []);

  const workspace = state.kind === "ready" ? state.workspace : null;
  const density = workspace?.user_preferences.density ?? "comfortable";
  const groups = useMemo(() => {
    const items = workspace?.modules.filter((item) => item.enabled && !(demo && item.id === "settings")) ?? [];
    const order = ["workspace", "data", "agentic"] as const;
    return order
      .map((id) => ({
        id,
        label: NAV_GROUP_LABEL[id],
        items: items.filter((item) => item.navigation_group === id),
      }))
      .filter((group) => group.items.length > 0);
  }, [workspace, demo]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setCommandOpen((value) => !value);
      }
      if (event.key === "Escape") {
        setCommandOpen(false);
        setMobileOpen(false);
        if (window.innerWidth < 1024) setPanelOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [setPanelOpen]);

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  const crumbs = breadcrumbs(
    pathname,
    workspace?.slug ?? "",
    workspace?.modules.filter((item) => item.enabled) ?? [],
  );
  const railCollapsed = desktop && collapsed;
  const sidebarOpen = desktop || mobileOpen;

  return (
    <div
      className="flex min-h-screen overflow-x-clip bg-[var(--bg)] text-[var(--text)]"
      style={{ ["--workspace-accent" as string]: workspace?.accent_color ?? "var(--accent)" }}
      data-density={density}
    >
      {mobileOpen ? (
        <button
          type="button"
          className="fixed inset-0 z-30 bg-black/50 md:hidden"
          aria-label="Close navigation"
          onClick={() => setMobileOpen(false)}
        />
      ) : null}
      <aside
        aria-label="Navigation"
        className={cn(
          "sticky top-0 z-40 flex h-screen shrink-0 flex-col border-r border-[var(--border)] bg-[var(--surface)]",
          railCollapsed ? "w-[3.25rem]" : "w-56",
          "max-md:fixed max-md:inset-y-0 max-md:left-0 max-md:w-56",
          !sidebarOpen && "max-md:invisible max-md:-translate-x-full",
        )}
      >
        <div className="flex h-[var(--header-h)] items-center gap-2 border-b border-[var(--border)] px-2.5">
          <Link href="/" className="flex min-w-0 items-center gap-2" aria-label="Cortex Aion">
            <ProductMark size={railCollapsed ? 28 : 30} />
            {!railCollapsed ? <ProductWordmark /> : null}
          </Link>
          <Button variant="ghost" className="ml-auto md:hidden" onClick={() => setMobileOpen(false)} aria-label="Close navigation">
            <X className="size-4" />
          </Button>
        </div>
        <div className="px-2 py-2">
          <WorkspaceSwitcher collapsed={railCollapsed} />
        </div>
        <nav className="flex-1 overflow-y-auto px-2 pb-2" aria-label="Primary">
          {groups.map((group) => (
            <div key={group.id} className="mb-3">
              {!railCollapsed ? (
                <p className="px-2 pb-1 text-[10px] font-medium tracking-[0.12em] text-[var(--muted)]">{group.label}</p>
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
                          active ? "nav-active font-medium" : "text-[var(--muted)] hover:bg-[var(--surface-2)] hover:text-[var(--text)]",
                          railCollapsed && "justify-center px-1",
                        )}
                      >
                        <Icon className="size-4 shrink-0" aria-hidden />
                        {!railCollapsed ? (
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
        {desktop ? (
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
        ) : null}
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="app-header sticky top-0 z-10 flex h-[var(--header-h)] items-center gap-2 border-b border-[var(--border)] bg-[var(--surface)] px-3 md:px-4">
          <Button
            variant="ghost"
            className="md:hidden"
            aria-label="Open navigation"
            onClick={() => setMobileOpen(true)}
          >
            <Menu className="size-4" />
          </Button>
          <nav aria-label="Breadcrumb" className="flex min-w-0 flex-1 items-center gap-1 text-sm">
            {crumbs.map((crumb, index) => (
              <span key={crumb.href} className="flex min-w-0 items-center gap-1">
                {index > 0 ? <ChevronRight className="size-3.5 shrink-0 text-[var(--muted)]" aria-hidden /> : null}
                <Link href={crumb.href} className="truncate hover:underline">
                  {crumb.label}
                </Link>
              </span>
            ))}
          </nav>
          {demo ? null : <Badge tone="muted">{status?.environment ?? "local"}</Badge>}
          <Button variant="ghost" onClick={() => setCommandOpen(true)} aria-label="Open command palette">
            <Command className="size-4" />
            <span className="hidden text-xs text-[var(--muted)] lg:inline" aria-hidden>⌘K</span>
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
            onClick={() => setPanelOpen(!panelOpen)}
          >
            <PanelRight className="size-4" />
          </Button>
        </header>
        {demo ? <DemoBar /> : null}
        <div className="flex min-h-0 flex-1">
          <main
            className={cn(
              "@container/main min-w-0 flex-1 overflow-auto px-4 py-4 md:px-6",
              density === "compact" && "py-3 md:px-4",
            )}
          >
            {children}
          </main>
          {panelOpen && !pathname.includes("/agent") ? (
            <aside
              className="fixed inset-y-0 right-0 z-30 flex w-full shrink-0 flex-col border-l border-[var(--border)] bg-[var(--surface)] text-sm sm:max-w-sm lg:sticky lg:top-[var(--header-h)] lg:z-0 lg:h-[calc(100vh-var(--header-h))] lg:w-[var(--panel-w)] lg:max-w-none"
              style={{ ["--panel-w" as string]: `${panelWidth}px` }}
              aria-label="Aion panel"
            >
              <button
                type="button"
                aria-label="Resize Aion panel"
                className="absolute inset-y-0 left-0 z-10 hidden w-1 lg:block cursor-col-resize bg-transparent hover:bg-[var(--accent)]"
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
                {demo ? <DemoAion /> : <AgentPanel />}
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
  if (entry?.route === "intelligence" && route.endsWith("/report")) {
    return [
      { href: workspaceHref(slug, "intelligence"), label: entry.display_name },
      { href: pathname, label: "Executive report" },
    ];
  }
  if (entry) return [{ href: workspaceHref(slug, entry.route), label: entry.display_name }];
  return [{ href: pathname, label: route || "Overview" }];
}
