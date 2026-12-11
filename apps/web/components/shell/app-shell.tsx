"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  ChevronRight,
  Command,
  Moon,
  PanelRight,
  Sun,
  PanelLeftClose,
  PanelLeftOpen,
} from "lucide-react";
import { useTheme } from "next-themes";
import { NAV_GROUPS, breadcrumbsFor } from "@/lib/nav";
import { cn } from "@/lib/utils";
import { WorkspaceSwitcher } from "@/components/shell/workspace-switcher";
import { CommandPalette } from "@/components/shell/command-palette";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { resolvedTheme, setTheme } = useTheme();
  const [collapsed, setCollapsed] = useState(false);
  const [commandOpen, setCommandOpen] = useState(false);
  const [panelOpen, setPanelOpen] = useState(false);
  const crumbs = breadcrumbsFor(pathname);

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

  return (
    <div className="flex min-h-screen bg-[var(--bg)] text-[var(--text)]">
      <aside
        className={cn(
          "sticky top-0 flex h-screen shrink-0 flex-col border-r border-[var(--border)] bg-[var(--surface)]",
          collapsed ? "w-[4.25rem]" : "w-60",
        )}
      >
        <div className="flex items-center gap-2 border-b border-[var(--border)] px-3 py-3">
          <span className="text-[11px] font-semibold tracking-[0.18em]">
            {collapsed ? "CA" : "CORTEX AION"}
          </span>
        </div>
        <div className="p-3">
          <WorkspaceSwitcher collapsed={collapsed} />
        </div>
        <nav className="flex-1 overflow-y-auto px-2 pb-3" aria-label="Primary">
          {NAV_GROUPS.map((group) => (
            <div key={group.id} className="mb-4">
              {!collapsed ? (
                <p className="px-2 pb-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-[var(--muted)]">
                  {group.label}
                </p>
              ) : null}
              <ul className="space-y-0.5">
                {group.items.map((item) => {
                  const active = item.href === "/" ? pathname === "/" : pathname.startsWith(item.href);
                  const Icon = item.icon;
                  return (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        title={item.label}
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
                            <span className="flex-1 truncate">{item.label}</span>
                            {!item.implemented ? (
                              <span className="text-[10px] text-[var(--muted)]">{item.sprint}</span>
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
            {crumbs.map((crumb, index) => (
              <span key={crumb.href} className="flex items-center gap-1">
                {index > 0 ? <ChevronRight className="size-3.5 text-[var(--muted)]" aria-hidden /> : null}
                <Link href={crumb.href} className="truncate hover:underline">
                  {crumb.label}
                </Link>
              </span>
            ))}
          </nav>
          <Badge tone="neutral">local</Badge>
          <Badge tone="accent">demo</Badge>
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
            aria-label="Toggle context panel"
            onClick={() => setPanelOpen((value) => !value)}
          >
            <PanelRight className="size-4" />
          </Button>
        </header>
        <div className="flex min-h-0 flex-1">
          <main className="min-w-0 flex-1 overflow-auto p-5 md:p-6">{children}</main>
          {panelOpen ? (
            <aside
              className="hidden w-72 shrink-0 border-l border-[var(--border)] bg-[var(--surface)] p-4 text-sm lg:block"
              aria-label="Context panel"
            >
              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-[var(--muted)]">
                Context
              </p>
              <p className="mt-2 text-[var(--muted)]">
                Panel foundation for record detail and agent evidence. Unused in Sprint 01 workflows.
              </p>
            </aside>
          ) : null}
        </div>
      </div>
      <CommandPalette open={commandOpen} onOpenChange={setCommandOpen} />
    </div>
  );
}
