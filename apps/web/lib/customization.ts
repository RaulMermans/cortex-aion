import { fetchJson, sendJson } from "@/lib/api";
import type {
  CompareWith,
  DashboardResponse,
  IntegrationHubResponse,
  OnboardingResponse,
  SavedBusinessView,
  WorkspaceDetail,
  WorkspaceDisplayPreferences,
  WorkspaceTemplate,
} from "@/lib/types";

export function fetchTemplates() {
  return fetchJson<{ templates: WorkspaceTemplate[]; registry_version: number }>("/api/v1/templates");
}

export function fetchDashboard(workspaceId: string, options: { period: string; compare: CompareWith; refresh?: boolean }) {
  const query = new URLSearchParams({ period: options.period, compare: options.compare });
  if (options.refresh) query.set("refresh", "true");
  return fetchJson<DashboardResponse>(`/api/v1/workspaces/${workspaceId}/dashboard?${query}`);
}

export function fetchOnboarding(workspaceId: string) {
  return fetchJson<OnboardingResponse>(`/api/v1/workspaces/${workspaceId}/onboarding`);
}

export function fetchSavedViews(workspaceId: string) {
  return fetchJson<{ views: SavedBusinessView[] }>(`/api/v1/workspaces/${workspaceId}/views`);
}

export function fetchIntegrationHub(workspaceId: string) {
  return fetchJson<IntegrationHubResponse>(`/api/v1/workspaces/${workspaceId}/integrations/hub`);
}

export function patchWorkspaceConfiguration(workspaceId: string, body: Record<string, unknown>) {
  return sendJson<WorkspaceDetail>(`/api/v1/workspaces/${workspaceId}/configuration`, "PATCH", body);
}

export function applyWorkspaceTemplate(workspaceId: string, templateId: string) {
  return sendJson<WorkspaceDetail>(`/api/v1/workspaces/${workspaceId}/templates/apply`, "POST", {
    template_id: templateId,
    confirm: true,
  });
}

export function patchUserPreferences(workspaceId: string, body: Record<string, unknown>) {
  return sendJson<WorkspaceDisplayPreferences>(`/api/v1/workspaces/${workspaceId}/preferences`, "PATCH", body);
}
