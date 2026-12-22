"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ApiError, fetchJson, sendJson } from "@/lib/api";
import { findModuleByRoute, workspaceHref } from "@/lib/modules";
import type {
  BootstrapResponse,
  ModuleDefinition,
  SystemStatus,
  WorkspaceDetail,
  WorkspaceSummary,
} from "@/lib/types";

type WorkspaceState =
  | { kind: "loading" }
  | { kind: "error"; message: string; status?: number }
  | { kind: "ready"; workspace: WorkspaceDetail; catalog: ModuleDefinition[] };

type WorkspaceContextValue = {
  state: WorkspaceState;
  slug: string;
  demo: boolean;
  workspaces: WorkspaceSummary[];
  archived: WorkspaceSummary[];
  status: SystemStatus | null;
  generation: number;
  reload: () => Promise<void>;
  switchTo: (target: WorkspaceSummary, currentRoute: string) => Promise<void>;
};

const WorkspaceContext = createContext<WorkspaceContextValue | null>(null);

export function WorkspaceProvider({ slug, children }: { slug: string; children: React.ReactNode }) {
  const router = useRouter();
  const slugRef = useRef(slug);
  slugRef.current = slug;
  const [state, setState] = useState<WorkspaceState>({ kind: "loading" });
  const [workspaces, setWorkspaces] = useState<WorkspaceSummary[]>([]);
  const [archived, setArchived] = useState<WorkspaceSummary[]>([]);
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [demo, setDemo] = useState(false);
  const [generation, setGeneration] = useState(0);

  const load = useCallback(async () => {
    const requested = slugRef.current;
    setState((current) => (current.kind === "ready" && current.workspace.slug === requested ? current : { kind: "loading" }));
    try {
      const [bootstrap, archivedList, system, workspaceResult] = await Promise.all([
        fetchJson<BootstrapResponse>("/api/v1/bootstrap"),
        fetchJson<{ workspaces: WorkspaceSummary[] }>("/api/v1/workspaces?include_archived=true"),
        fetchJson<SystemStatus>("/api/v1/system/status").catch(() => null),
        fetchJson<WorkspaceDetail>(`/api/v1/workspaces/slug/${requested}`).then(
          (workspace) => ({ ok: true as const, workspace }),
          (error: unknown) => ({ ok: false as const, error }),
        ),
      ]);
      if (slugRef.current !== requested) return;
      setWorkspaces(bootstrap.workspaces);
      setDemo(Boolean(bootstrap.public_demo));
      setArchived(archivedList.workspaces.filter((item) => item.status === "archived"));
      setStatus(system);
      if (!workspaceResult.ok) {
        throw workspaceResult.error;
      }
      setState({ kind: "ready", workspace: workspaceResult.workspace, catalog: bootstrap.modules });
      setGeneration((value) => value + 1);
    } catch (error: unknown) {
      if (slugRef.current !== requested) return;
      const message = error instanceof ApiError ? error.message : "Backend unavailable.";
      const statusCode = error instanceof ApiError ? error.status : 0;
      setState({ kind: "error", message, status: statusCode });
    }
  }, []);

  useEffect(() => {
    void load();
  }, [slug, load]);

  const switchTo = useCallback(
    async (target: WorkspaceSummary, currentRoute: string) => {
      const detail = await fetchJson<WorkspaceDetail>(`/api/v1/workspaces/${target.id}`);
      const enabled = new Set(
        detail.modules.filter((module) => module.enabled).map((module) => module.id),
      );
      const currentModule = findModuleByRoute(detail.modules, currentRoute);
      const nextRoute = currentModule && enabled.has(currentModule.id) ? currentRoute : "overview";
      await sendJson("/api/v1/preferences", "PATCH", { preferred_workspace_id: target.id });
      router.push(workspaceHref(target.slug, nextRoute));
    },
    [router],
  );

  const value = useMemo<WorkspaceContextValue>(
    () => ({
      state,
      slug,
      demo,
      workspaces,
      archived,
      status,
      generation,
      reload: load,
      switchTo,
    }),
    [archived, demo, generation, load, slug, state, status, switchTo, workspaces],
  );

  return <WorkspaceContext.Provider value={value}>{children}</WorkspaceContext.Provider>;
}

export function useWorkspaceContext() {
  const value = useContext(WorkspaceContext);
  if (!value) {
    throw new Error("WorkspaceProvider is required");
  }
  return value;
}
