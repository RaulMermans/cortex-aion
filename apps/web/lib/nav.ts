import type { LucideIcon } from "lucide-react";
import {
  Activity,
  Bot,
  ClipboardCheck,
  Database,
  FolderSearch,
  GitBranch,
  LayoutDashboard,
  LineChart,
  Network,
  Settings,
  ShoppingBag,
  Users,
  Workflow,
} from "lucide-react";

export type NavItem = {
  href: string;
  label: string;
  icon: LucideIcon;
  implemented: boolean;
  sprint?: string;
};

export type NavGroup = {
  id: string;
  label: string;
  items: NavItem[];
};

export const NAV_GROUPS: NavGroup[] = [
  {
    id: "workspace",
    label: "Workspace",
    items: [
      { href: "/", label: "Overview", icon: LayoutDashboard, implemented: true },
      { href: "/intelligence", label: "Intelligence", icon: LineChart, implemented: false, sprint: "05" },
      { href: "/customers", label: "Customers", icon: Users, implemented: false, sprint: "06" },
      { href: "/commerce", label: "Commerce", icon: ShoppingBag, implemented: false, sprint: "05" },
      { href: "/investigations", label: "Investigations", icon: FolderSearch, implemented: true },
    ],
  },
  {
    id: "data",
    label: "Data Platform",
    items: [
      { href: "/data/hub", label: "Data Hub", icon: Database, implemented: false, sprint: "03" },
      { href: "/data/ontology", label: "Ontology", icon: Network, implemented: false, sprint: "04" },
      { href: "/data/pipelines", label: "Pipelines", icon: GitBranch, implemented: false, sprint: "07" },
      { href: "/data/quality", label: "Data Quality", icon: Activity, implemented: false, sprint: "07" },
    ],
  },
  {
    id: "agentic",
    label: "Agentic OS",
    items: [
      { href: "/agent", label: "Aion Agent", icon: Bot, implemented: false, sprint: "09" },
      { href: "/automations", label: "Automations", icon: Workflow, implemented: false, sprint: "10" },
      { href: "/approvals", label: "Approvals", icon: ClipboardCheck, implemented: false, sprint: "10" },
      { href: "/settings", label: "Settings", icon: Settings, implemented: true },
    ],
  },
];

export const ALL_NAV_ITEMS: NavItem[] = NAV_GROUPS.flatMap((group) => group.items);

export function breadcrumbsFor(pathname: string): { href: string; label: string }[] {
  if (pathname === "/") return [{ href: "/", label: "Overview" }];
  if (pathname.startsWith("/investigations/nyc311")) {
    return [
      { href: "/investigations", label: "Investigations" },
      { href: "/investigations/nyc311", label: "NYC 311" },
    ];
  }
  const item = ALL_NAV_ITEMS.find((entry) => entry.href === pathname);
  if (item) return [{ href: item.href, label: item.label }];
  return [{ href: pathname, label: pathname }];
}
