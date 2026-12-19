import type { LucideIcon } from "lucide-react";
import {
  Activity,
  Bot,
  Briefcase,
  Building2,
  ClipboardCheck,
  Database,
  FolderSearch,
  GitBranch,
  Hotel,
  LayoutDashboard,
  Layers,
  LineChart,
  Network,
  Plug,
  Settings,
  ShoppingBag,
  Sparkles,
  Store,
  Users,
  Workflow,
} from "lucide-react";

export const ICON_MAP: Record<string, LucideIcon> = {
  "layout-dashboard": LayoutDashboard,
  "line-chart": LineChart,
  users: Users,
  "shopping-bag": ShoppingBag,
  "folder-search": FolderSearch,
  database: Database,
  plug: Plug,
  network: Network,
  "git-branch": GitBranch,
  activity: Activity,
  bot: Bot,
  workflow: Workflow,
  "clipboard-check": ClipboardCheck,
  settings: Settings,
  building: Building2,
  store: Store,
  hotel: Hotel,
  briefcase: Briefcase,
  layers: Layers,
  spark: Sparkles,
};

export const NAV_GROUP_LABEL: Record<string, string> = {
  workspace: "Workspace",
  data: "Data Platform",
  agentic: "Agentic OS",
};

export function iconFor(id: string): LucideIcon {
  return ICON_MAP[id] ?? Layers;
}

export function workspaceHref(slug: string, route = "overview"): string {
  const trimmed = route.replace(/^\/+/, "");
  return `/w/${slug}/${trimmed}`;
}

export function modulePathFromSegments(segments: string[] | undefined): string {
  if (!segments || segments.length === 0) return "overview";
  return segments.join("/");
}

export function findModuleByRoute<T extends { route: string }>(
  modules: T[],
  route: string,
): T | undefined {
  const exact = modules.find((item) => item.route === route);
  if (exact) return exact;
  return modules.find((item) => route === item.route || route.startsWith(`${item.route}/`));
}

export function slugify(value: string): string {
  return value
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 64);
}

export const TEMPLATE_PRESETS: Record<
  string,
  { label: string; description: string; industry: string; modules: string[] }
> = {
  general: {
    label: "General business",
    description: "Overview, intelligence, customers, investigations and data hub.",
    industry: "general",
    modules: [
      "overview",
      "intelligence",
      "customers",
      "investigations",
      "data.hub",
      "data.connections",
      "data.ontology",
      "data.pipelines",
      "data.quality",
      "agent",
      "automations",
      "approvals",
      "settings",
    ],
  },
  retail: {
    label: "Retail",
    description: "Full module set for a retail operating environment.",
    industry: "retail",
    modules: [
      "overview",
      "intelligence",
      "customers",
      "commerce",
      "investigations",
      "data.hub",
      "data.connections",
      "data.ontology",
      "data.pipelines",
      "data.quality",
      "agent",
      "automations",
      "approvals",
      "settings",
    ],
  },
  hospitality: {
    label: "Hospitality",
    description: "Guest, operations and agent modules without commerce.",
    industry: "hospitality",
    modules: [
      "overview",
      "intelligence",
      "customers",
      "investigations",
      "data.hub",
      "data.connections",
      "data.ontology",
      "data.pipelines",
      "data.quality",
      "agent",
      "automations",
      "approvals",
      "settings",
    ],
  },
  blank: {
    label: "Blank workspace",
    description: "Mandatory platform modules only. No fabricated datasets or ontology.",
    industry: "general",
    modules: ["overview", "investigations", "automations", "approvals", "settings"],
  },
};
