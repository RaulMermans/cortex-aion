import { useCallback, useEffect, useState } from "react";
import { ApiError, apiUrl, sendJson } from "@/lib/api";
import type { ReportDocument, ReportItem } from "@/lib/types";

/** The outline of a report. Results are never stored here: the server calculates them each time. */
export type ReportDraft = { title: string; objective: string; period: string; items: ReportItem[] };

export const MAX_ITEMS = 16;
const EMPTY: ReportDraft = { title: "", objective: "", period: "", items: [] };
const CHANGED = "cortex-report-draft";
const keyFor = (workspaceId: string) => `cortex-report:${workspaceId}`;

export function readDraft(workspaceId: string): ReportDraft {
  try {
    const stored = JSON.parse(window.localStorage.getItem(keyFor(workspaceId)) ?? "null");
    return stored && Array.isArray(stored.items) ? { ...EMPTY, ...stored } : EMPTY;
  } catch {
    return EMPTY;
  }
}

export function writeDraft(workspaceId: string, draft: ReportDraft) {
  try {
    window.localStorage.setItem(keyFor(workspaceId), JSON.stringify(draft));
  } catch {
    /* Private windows may refuse storage. The draft then lasts until the page closes. */
  }
  window.dispatchEvent(new CustomEvent(CHANGED, { detail: { workspaceId, draft } }));
}

/** Returns false when the report is full. */
export function addToReport(workspaceId: string, ...items: ReportItem[]): boolean {
  const draft = readDraft(workspaceId);
  if (draft.items.length + items.length > MAX_ITEMS) return false;
  writeDraft(workspaceId, { ...draft, items: [...draft.items, ...items] });
  return true;
}

export function useReportDraft(workspaceId: string | undefined) {
  const [draft, setDraft] = useState<ReportDraft>(EMPTY);
  useEffect(() => {
    if (!workspaceId) return;
    setDraft(readDraft(workspaceId));
    const onChange = (event: Event) => {
      const detail = (event as CustomEvent<{ workspaceId: string; draft: ReportDraft }>).detail;
      if (detail.workspaceId === workspaceId) setDraft(detail.draft);
    };
    window.addEventListener(CHANGED, onChange);
    return () => window.removeEventListener(CHANGED, onChange);
  }, [workspaceId]);
  const update = useCallback((next: ReportDraft) => workspaceId && writeDraft(workspaceId, next), [workspaceId]);
  return [draft, update] as const;
}

function body(draft: ReportDraft) {
  return {
    title: draft.title.trim() || "Executive report",
    objective: draft.objective.trim() || undefined,
    period: draft.period.trim() || undefined,
    items: draft.items,
  };
}

export function renderReport(workspaceId: string, draft: ReportDraft) {
  return sendJson<ReportDocument>(`/api/v1/workspaces/${workspaceId}/reports/render`, "POST", body(draft));
}

export async function reportMarkdown(workspaceId: string, draft: ReportDraft): Promise<string> {
  const response = await fetch(apiUrl(`/api/v1/workspaces/${workspaceId}/reports/render`), {
    method: "POST",
    cache: "no-store",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...body(draft), format: "markdown" }),
  });
  if (!response.ok) throw new ApiError("The report could not be exported.", response.status);
  return response.text();
}

export function download(content: Blob, filename: string) {
  const url = URL.createObjectURL(content);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
