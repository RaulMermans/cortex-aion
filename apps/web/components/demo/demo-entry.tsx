"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight } from "lucide-react";
import { Delta, PlotChart } from "@/components/intelligence/charts";
import { fetchDashboard } from "@/lib/customization";
import { DEMO_SLUG } from "@/lib/demo";
import { formatHeadline, formatRange } from "@/lib/intelligence";
import { workspaceHref } from "@/lib/modules";
import { studioHref } from "@/lib/studio";
import type { DashboardResponse, MetricPayload } from "@/lib/types";

/** First page of the public demonstration. Every figure and link comes from the running product. */
export function DemoEntry({ workspaceId }: { workspaceId: string }) {
  const [board, setBoard] = useState<DashboardResponse | null>(null);
  useEffect(() => {
    // The page works without it; it only adds the chart and a more specific link.
    fetchDashboard(workspaceId, { period: "91d", compare: "previous_period", refresh: false }).then(setBoard).catch(() => undefined);
  }, [workspaceId]);

  const trend = board?.widgets.find((item) => item.type === "metric_trend" && item.status === "ok");
  const data = trend?.payload as unknown as MetricPayload | undefined;
  const steps = [
    { title: "Explore business performance", text: "Key figures, what changed and what needs attention.", href: workspaceHref(DEMO_SLUG, "overview") },
    { title: "Investigate an unusual metric", text: "See which days stand out, and the rule that found them.", href: data ? studioHref(DEMO_SLUG, data.query, "line", "previous_period") : workspaceHref(DEMO_SLUG, "intelligence") },
    { title: "Preview a governed decision", text: "Approve or reject a proposal and read its audit trail.", href: workspaceHref(DEMO_SLUG, "approvals?next=pending") },
    { title: "See what Aion receives", text: "The evidence an AI agent is given, with an example reply.", href: workspaceHref(DEMO_SLUG, "agent") },
  ];

  return (
    <main className="mx-auto grid min-h-dvh w-full max-w-6xl content-center gap-10 px-5 py-10 md:px-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.05fr)] lg:gap-16">
      <div className="min-w-0">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src="/brand/cortex-aion-mark.png" alt="" width={56} height={56} />
        <h1 className="mt-5 text-3xl font-semibold tracking-tight sm:text-4xl">Cortex Aion</h1>
        <p className="mt-3 max-w-md text-base leading-7 text-[var(--muted)]">
          Business figures, the evidence behind them and the decisions that follow, in one system built on Azure.
        </p>
        <Link
          href={workspaceHref(DEMO_SLUG, "overview")}
          className="mt-6 inline-flex h-11 items-center gap-2 rounded-[var(--radius)] bg-[var(--accent)] px-5 text-sm font-medium text-[var(--accent-fg)] hover:opacity-90"
        >
          Open the Command Center
          <ArrowRight className="size-4" aria-hidden />
        </Link>
        <p className="mt-6 max-w-md text-sm leading-6 text-[var(--muted)]">
          This is the working product with invented data for a fictional hotel group. You need no account. What you change is visible only to you and is deleted after 30 minutes without use. Live Azure data and the AI agent are switched off here.
        </p>
      </div>
      <div className="min-w-0 self-center">
        {data ? (
          <figure className="mb-6">
            <figcaption className="mb-2 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
              <span className="text-sm">
                {trend?.title} <span className="text-[var(--muted)]">{board?.period?.date_from ? formatRange(board.period.date_from, board.period.date_to) : ""}, synthetic</span>
              </span>
              <span className="text-sm tabular-nums">
                {formatHeadline(data.value, data.unit, data.currency)} {data.comparison.status === "ok" ? <Delta comparison={data.comparison} unit={data.unit} /> : null}
              </span>
            </figcaption>
            <PlotChart points={data.series} grain={data.query.time_granularity ?? "week"} label={trend?.title ?? "Trend"} unit={data.unit} currency={data.currency} height={190} />
          </figure>
        ) : (
          <div className="mb-6 h-[218px]" aria-hidden />
        )}
        <h2 className="sr-only">Guided starting points</h2>
        <ul className="divide-y divide-[var(--border)] border-y border-[var(--border)]">
          {steps.map((step) => (
            <li key={step.title}>
              <Link href={step.href} className="group flex items-center gap-4 py-3.5 hover:bg-[var(--surface)]">
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-medium">{step.title}</span>
                  <span className="mt-0.5 block text-sm text-[var(--muted)]">{step.text}</span>
                </span>
                <ArrowRight className="size-4 shrink-0 text-[var(--muted)] group-hover:text-[var(--accent)]" aria-hidden />
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </main>
  );
}
