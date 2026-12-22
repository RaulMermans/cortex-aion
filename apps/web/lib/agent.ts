import { fetchJson, sendJson } from "@/lib/api";
import type {
  AgentResourceAttachment,
  AgentStatusResponse,
  AgentTurn,
  AssembledContext,
  ConversationDetail,
  ConversationSummary,
  ExecutionEvent,
  ToolResult,
} from "@/lib/types";

export function fetchAgentStatus(workspaceId: string) {
  return fetchJson<AgentStatusResponse>(`/api/v1/workspaces/${workspaceId}/agent/status`);
}

export function resolveAgentContext(
  workspaceId: string,
  body: { active_module: string; resource?: AgentResourceAttachment },
) {
  return sendJson<AssembledContext>(`/api/v1/workspaces/${workspaceId}/agent/context/resolve`, "POST", body);
}

export function listConversations(workspaceId: string, includeArchived = false) {
  const suffix = includeArchived ? "?include_archived=true" : "";
  return fetchJson<{ conversations: ConversationSummary[] }>(
    `/api/v1/workspaces/${workspaceId}/agent/conversations${suffix}`,
  );
}

export function createConversation(workspaceId: string, title?: string) {
  return sendJson<ConversationDetail>(`/api/v1/workspaces/${workspaceId}/agent/conversations`, "POST", {
    title: title || undefined,
  });
}

export function fetchConversation(workspaceId: string, conversationId: string) {
  return fetchJson<ConversationDetail>(`/api/v1/workspaces/${workspaceId}/agent/conversations/${conversationId}`);
}

export function patchConversation(
  workspaceId: string,
  conversationId: string,
  body: { title?: string; archived?: boolean },
) {
  return sendJson<ConversationDetail>(
    `/api/v1/workspaces/${workspaceId}/agent/conversations/${conversationId}`,
    "PATCH",
    body,
  );
}

/** A resend of the same message reuses its key, so an answer lost in transit is not paid for twice. */
export function turnKeys() {
  let last = { conversation: "", content: "", key: "" };
  return {
    keyFor(conversation: string, content: string) {
      if (last.conversation !== conversation || last.content !== content) {
        last = { conversation, content, key: crypto.randomUUID() };
      }
      return last.key;
    },
    done() {
      last = { conversation: "", content: "", key: "" };
    },
  };
}

export function createTurn(
  workspaceId: string,
  conversationId: string,
  body: {
    content: string;
    active_module?: string;
    resource?: AgentResourceAttachment;
    harness_scenario?: "horizon_metric" | "retailsur_investigation" | "provider_unavailable";
    idempotency_key?: string;
  },
) {
  return sendJson<AgentTurn>(
    `/api/v1/workspaces/${workspaceId}/agent/conversations/${conversationId}/turns`,
    "POST",
    body,
  );
}

export function fetchTurnEvents(workspaceId: string, turnId: string) {
  return fetchJson<{ events: ExecutionEvent[] }>(`/api/v1/workspaces/${workspaceId}/agent/turns/${turnId}/events`);
}

export function executeAgentTool(workspaceId: string, toolName: string, args: Record<string, unknown> = {}) {
  return sendJson<ToolResult>(`/api/v1/workspaces/${workspaceId}/agent/tools/execute`, "POST", {
    tool_name: toolName,
    arguments: args,
  });
}

/** Starting points for each module. They only fill the message box. */
export function suggestedQuestions(moduleId: string): string[] {
  const byModule: Record<string, string[]> = {
    overview: [
      "Explain how the business performed in this period.",
      "What changed most, and where did it happen?",
      "What should we investigate next, and why?",
      "Which operational or data issues could affect these numbers?",
    ],
    intelligence: [
      "Explain this metric and how it is calculated.",
      "Compare this period with the earlier one.",
      "Which groups contributed most to the change?",
    ],
    customers: ["Which entities are related to this record?", "What can we measure for this entity?"],
    "data.quality": ["Which datasets have quality issues?", "Which metrics could be affected by these issues?"],
    "data.pipelines": ["What is the current state of our data pipelines?", "Explain the last failed pipeline run."],
    investigations: [
      "What evidence supports this investigation?",
      "What evidence is missing before we can decide?",
      "Suggest a follow-up that a person can review.",
    ],
    approvals: ["What would these proposals change, and what evidence supports them?"],
    automations: ["Which actions are allowed in this workspace, and which need approval?"],
  };
  return byModule[moduleId] ?? ["What are the main business metrics?", "Which datasets have quality issues?", "What is the current state of our data pipelines?"];
}
