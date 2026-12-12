import { fetchJson, sendJson, apiUrl } from "@/lib/api";
import type {
  ActivityEvent,
  AgentInvestigationContext,
  Decision,
  EvidenceAttachPayload,
  EvidenceItem,
  Finding,
  FollowUp,
  Hypothesis,
  InvestigationDetail,
  InvestigationListResponse,
} from "@/lib/types";

export function fetchInvestigations(
  workspaceId: string,
  params?: { q?: string; status?: string; category?: string; priority?: string },
) {
  const query = new URLSearchParams();
  if (params?.q) query.set("q", params.q);
  if (params?.status) query.set("status", params.status);
  if (params?.category) query.set("category", params.category);
  if (params?.priority) query.set("priority", params.priority);
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return fetchJson<InvestigationListResponse>(`/api/v1/workspaces/${workspaceId}/investigations${suffix}`);
}

export function fetchInvestigation(workspaceId: string, investigationId: string) {
  return fetchJson<InvestigationDetail>(`/api/v1/workspaces/${workspaceId}/investigations/${investigationId}`);
}

export function createInvestigation(
  workspaceId: string,
  body: {
    title: string;
    description?: string;
    business_question?: string;
    category?: string;
    priority?: string;
  },
) {
  return sendJson<InvestigationDetail>(`/api/v1/workspaces/${workspaceId}/investigations`, "POST", body);
}

export function patchInvestigation(workspaceId: string, investigationId: string, body: Record<string, unknown>) {
  return sendJson<InvestigationDetail>(
    `/api/v1/workspaces/${workspaceId}/investigations/${investigationId}`,
    "PATCH",
    body,
  );
}

export function transitionInvestigation(workspaceId: string, investigationId: string, body: Record<string, unknown>) {
  return sendJson<InvestigationDetail>(
    `/api/v1/workspaces/${workspaceId}/investigations/${investigationId}/transition`,
    "POST",
    body,
  );
}

export function attachEvidence(workspaceId: string, investigationId: string, body: EvidenceAttachPayload) {
  return sendJson<EvidenceItem>(
    `/api/v1/workspaces/${workspaceId}/investigations/${investigationId}/evidence`,
    "POST",
    body,
  );
}

export function addHypothesis(workspaceId: string, investigationId: string, body: Record<string, unknown>) {
  return sendJson<Hypothesis>(
    `/api/v1/workspaces/${workspaceId}/investigations/${investigationId}/hypotheses`,
    "POST",
    body,
  );
}

export function patchHypothesis(
  workspaceId: string,
  investigationId: string,
  hypothesisId: string,
  body: Record<string, unknown>,
) {
  return sendJson<Hypothesis>(
    `/api/v1/workspaces/${workspaceId}/investigations/${investigationId}/hypotheses/${hypothesisId}`,
    "PATCH",
    body,
  );
}

export function addFinding(workspaceId: string, investigationId: string, body: Record<string, unknown>) {
  return sendJson<Finding>(`/api/v1/workspaces/${workspaceId}/investigations/${investigationId}/findings`, "POST", body);
}

export function addDecision(workspaceId: string, investigationId: string, body: Record<string, unknown>) {
  return sendJson<Decision>(`/api/v1/workspaces/${workspaceId}/investigations/${investigationId}/decisions`, "POST", body);
}

export function addFollowUp(workspaceId: string, investigationId: string, body: Record<string, unknown>) {
  return sendJson<FollowUp>(
    `/api/v1/workspaces/${workspaceId}/investigations/${investigationId}/follow-ups`,
    "POST",
    body,
  );
}

export function patchFollowUp(
  workspaceId: string,
  investigationId: string,
  followUpId: string,
  body: Record<string, unknown>,
) {
  return sendJson<FollowUp>(
    `/api/v1/workspaces/${workspaceId}/investigations/${investigationId}/follow-ups/${followUpId}`,
    "PATCH",
    body,
  );
}

export function fetchInvestigationActivity(workspaceId: string, investigationId: string) {
  return fetchJson<{ activity: ActivityEvent[] }>(
    `/api/v1/workspaces/${workspaceId}/investigations/${investigationId}/activity`,
  );
}

export function fetchInvestigationContext(workspaceId: string, investigationId: string) {
  return fetchJson<AgentInvestigationContext>(
    `/api/v1/workspaces/${workspaceId}/investigations/${investigationId}/context`,
  );
}

export function reportUrl(workspaceId: string, investigationId: string, format: "json" | "markdown") {
  return apiUrl(`/api/v1/workspaces/${workspaceId}/investigations/${investigationId}/report?format=${format}`);
}

export function statusTone(status: string): "accent" | "warn" | "neutral" | "muted" {
  if (status === "resolved" || status === "supported" || status === "recorded" || status === "complete") return "accent";
  if (status === "contradicted" || status === "withdrawn" || status === "critical") return "warn";
  if (status === "archived" || status === "proposed" || status === "demonstration") return "muted";
  return "neutral";
}
