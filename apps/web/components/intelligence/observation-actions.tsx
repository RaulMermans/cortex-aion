"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { AskAion } from "@/components/ask-aion";
import { AttachToInvestigation } from "@/components/investigations/attach-dialog";
import { Button } from "@/components/ui/button";
import { addToReport } from "@/lib/report";
import { studioHref } from "@/lib/studio";
import { useWorkspaceContext } from "@/lib/workspace-context";
import type { AnalyticalQuery, ChartType, CompareWith } from "@/lib/types";

/** Something a person selected: what to calculate and how to name it. The server works out the value again. */
export type Observation = {
  title: string;
  query: AnalyticalQuery;
  compare?: CompareWith;
  chart?: ChartType;
  prompt?: string;
  /** The chart a point was picked from, so Aion sees the values around it and not only that one. */
  within?: { query: AnalyticalQuery; compare?: CompareWith; key: string; split: string | null };
};

export function evidenceKind(query: AnalyticalQuery) {
  return query.time_granularity ? "analytical_timeseries" : query.group_by_property_ids?.length ? "analytical_grouped" : "analytical_metric";
}

export function ObservationActions({ observation, openInStudio = true }: { observation: Observation; openInStudio?: boolean }) {
  const { state } = useWorkspaceContext();
  const [note, setNote] = useState<string | null>(null);
  useEffect(() => setNote(null), [observation.title]);
  if (state.kind !== "ready") return null;
  const { workspace } = state;
  const { title, query, compare = "none", chart, within } = observation;
  const studio = workspace.modules.some((item) => item.id === "intelligence" && item.enabled);
  return (
    <div className="flex flex-wrap items-center gap-2">
      <AskAion
        label="Explain with Aion"
        prompt={observation.prompt ?? `Explain ${title}. What does the evidence show, and what is still unknown?`}
        attachment={{
          resource_type: "analytical_query",
          resource_id: query.metric_id,
          metric_id: query.metric_id,
          label: title.slice(0, 200),
          ...(within ? { query: within.query, compare: within.compare ?? "none", point_key: within.key, point_split: within.split } : { query, compare }),
        }}
      />
      {openInStudio && studio ? (
        <Link href={studioHref(workspace.slug, query, chart ?? null, compare)} className="rounded-[var(--radius)] border border-[var(--border)] bg-[var(--surface-2)] px-3 py-1.5 text-sm font-medium hover:bg-[var(--surface-3)]">
          Analyse
        </Link>
      ) : null}
      <AttachToInvestigation payload={{ kind: evidenceKind(query), query, title }} suggestedTitle={`Review: ${title}`} />
      {studio ? (
        <Button
          onClick={() =>
            setNote(
              addToReport(workspace.id, { kind: "analysis", heading: title.slice(0, 160), chart_type: chart ?? "kpi", query: { ...query, compare } })
                ? "added"
                : "full",
            )
          }
        >
          Add to report
        </Button>
      ) : null}
      <span role="status" className="text-xs text-[var(--muted)]">
        {note === "added" ? (
          <>
            Added.{" "}
            <Link href={`/w/${workspace.slug}/intelligence/report`} className="text-[var(--accent)] hover:underline">
              Open report
            </Link>
          </>
        ) : note === "full" ? (
          "The report is full. Remove a section first."
        ) : null}
      </span>
    </div>
  );
}
