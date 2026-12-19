import { fetchJson, sendJson } from "@/lib/api";
import type {
  ActionDefinition,
  GovernanceAuditEvent,
  GovernanceOverview,
  ProposalCreateRequest,
  ProposalDetail,
  ProposalListResponse,
} from "@/lib/types";

export function fetchActions(workspaceId: string) {
  return fetchJson<{ actions: ActionDefinition[] }>(`/api/v1/workspaces/${workspaceId}/actions`);
}

export function fetchGovernanceOverview(workspaceId: string) {
  return fetchJson<GovernanceOverview>(`/api/v1/workspaces/${workspaceId}/governance/overview`);
}

export function fetchProposals(
  workspaceId: string,
  params?: { status?: string; action_id?: string; risk?: string },
) {
  const query = new URLSearchParams();
  if (params?.status) query.set("status", params.status);
  if (params?.action_id) query.set("action_id", params.action_id);
  if (params?.risk) query.set("risk", params.risk);
  const suffix = query.size ? `?${query.toString()}` : "";
  return fetchJson<ProposalListResponse>(`/api/v1/workspaces/${workspaceId}/proposals${suffix}`);
}

export function fetchProposal(workspaceId: string, proposalId: string) {
  return fetchJson<ProposalDetail>(`/api/v1/workspaces/${workspaceId}/proposals/${proposalId}`);
}

export function createProposal(workspaceId: string, payload: ProposalCreateRequest) {
  return sendJson<ProposalDetail>(`/api/v1/workspaces/${workspaceId}/proposals`, "POST", payload);
}

export function patchProposal(workspaceId: string, proposalId: string, payload: { payload?: Record<string, unknown>; justification?: string }) {
  return sendJson<ProposalDetail>(`/api/v1/workspaces/${workspaceId}/proposals/${proposalId}`, "PATCH", payload);
}

export function validateProposal(workspaceId: string, proposalId: string) {
  return sendJson<ProposalDetail>(`/api/v1/workspaces/${workspaceId}/proposals/${proposalId}/validate`, "POST");
}

export function submitProposal(workspaceId: string, proposalId: string) {
  return sendJson<ProposalDetail>(`/api/v1/workspaces/${workspaceId}/proposals/${proposalId}/submit`, "POST");
}

export function approveProposal(
  workspaceId: string,
  proposalId: string,
  payload: { rationale: string; revision: number; payload_hash: string },
) {
  return sendJson<ProposalDetail>(`/api/v1/workspaces/${workspaceId}/proposals/${proposalId}/approve`, "POST", payload);
}

export function rejectProposal(
  workspaceId: string,
  proposalId: string,
  payload: { rationale: string; revision: number; payload_hash: string },
) {
  return sendJson<ProposalDetail>(`/api/v1/workspaces/${workspaceId}/proposals/${proposalId}/reject`, "POST", payload);
}

export function cancelProposal(workspaceId: string, proposalId: string) {
  return sendJson<ProposalDetail>(`/api/v1/workspaces/${workspaceId}/proposals/${proposalId}/cancel`, "POST");
}

export function executeProposal(workspaceId: string, proposalId: string) {
  return sendJson<ProposalDetail>(`/api/v1/workspaces/${workspaceId}/proposals/${proposalId}/execute`, "POST");
}

export function fetchProposalAudit(workspaceId: string, proposalId: string) {
  return fetchJson<{ events: GovernanceAuditEvent[] }>(
    `/api/v1/workspaces/${workspaceId}/proposals/${proposalId}/audit`,
  );
}

export function riskTone(risk: string): "warn" | "muted" | "neutral" | "danger" {
  if (risk === "high") return "danger";
  if (risk === "low") return "muted";
  return "neutral";
}

export function statusTone(status: string): "accent" | "warn" | "muted" | "neutral" {
  if (status === "pending_approval") return "accent";
  if (status === "blocked" || status === "rejected") return "warn";
  if (status === "approved") return "neutral";
  return "muted";
}
