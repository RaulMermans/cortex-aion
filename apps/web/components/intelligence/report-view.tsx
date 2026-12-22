"use client";

import { ChartView, Delta } from "@/components/intelligence/charts";
import { formatHeadline, formatRange, formatTime, modeLabel } from "@/lib/intelligence";
import type { ReportDocument, ReportSection } from "@/lib/types";

const AUTHOR: Record<ReportSection["author"], string> = {
  calculated: "Calculated",
  recorded: "From workspace records",
  person: "Written by a person",
  aion: "Written by Aion (AI). Not a calculated result.",
};

export function ReportView({ report }: { report: ReportDocument }) {
  // Neighbouring single numbers read as one row of indicators.
  const blocks: ReportSection[][] = [];
  for (const section of report.sections) {
    const last = blocks[blocks.length - 1];
    if (isNumber(section) && last && isNumber(last[0])) last.push(section);
    else blocks.push([section]);
  }
  return (
    <article className="panel mx-auto max-w-4xl space-y-8 px-5 py-6 sm:px-10 sm:py-9 print:max-w-none print:border-0 print:p-0" aria-label={report.title}>
      <header className="border-b-2 border-[var(--accent)] pb-5">
        <p className="text-sm text-[var(--muted)]">{report.workspace_name}</p>
        <h2 className="mt-1 text-2xl font-semibold tracking-tight text-balance">{report.title}</h2>
        <p className="mt-2 text-sm text-[var(--muted)]">
          {report.period ? `${report.period}. ` : ""}Calculated {formatTime(report.generated_at)}.
        </p>
        {report.data_kinds.includes("synthetic") ? (
          <p className="mt-3 text-sm font-medium">Contains synthetic demonstration data. These are not real business results.</p>
        ) : null}
        {report.objective ? <p className="mt-4 max-w-prose text-[15px] leading-relaxed whitespace-pre-wrap">{report.objective}</p> : null}
      </header>
      {blocks.map((block, index) => (isNumber(block[0]) ? <Numbers key={index} sections={block} /> : <SectionView key={index} section={block[0]} repeated={isRepeated(block[0], blocks.slice(0, index).flat())} />))}
      <Sources sections={report.sections} />
    </article>
  );
}

function isNumber(section: ReportSection) {
  return section.kind === "analysis" && section.chart_type === "kpi";
}

/** The same total for the same period is already shown further up. */
function isRepeated(section: ReportSection, earlier: ReportSection[]) {
  const same = (item: ReportSection) =>
    JSON.stringify([item.analysis?.result.metric_id, item.analysis?.result.value, item.analysis?.period.date_from, item.analysis?.period.date_to, item.analysis?.query.filters]);
  return section.available && Boolean(section.analysis) && earlier.some((item) => item.available && same(item) === same(section));
}

function Numbers({ sections }: { sections: ReportSection[] }) {
  return (
    <section className="report-section grid gap-x-8 gap-y-6 sm:grid-cols-2" aria-label="Key figures">
      {sections.map((section, index) => (
        <div key={index} className="border-t border-[var(--border)] pt-3">
          <h3 className="text-sm text-[var(--muted)]">{section.heading}</h3>
          <Figure section={section} />
          {section.text ? <p className="mt-2 text-sm whitespace-pre-wrap">{section.text}</p> : null}
        </div>
      ))}
    </section>
  );
}

function Figure({ section }: { section: ReportSection }) {
  const { analysis } = section;
  if (!section.available || !analysis) return <p className="mt-1 text-sm">Not available. {section.message}</p>;
  const { result, comparison, period } = analysis;
  return (
    <>
      <p className="mt-0.5 text-2xl font-semibold tracking-tight tabular-nums">{formatHeadline(result.value, result.unit, result.currency)}</p>
      <p className="mt-0.5 text-xs text-[var(--muted)]">
        {comparison.status === "ok" ? (
          <>
            <Delta comparison={comparison} unit={result.unit} className="text-[var(--text)]" /> from {formatHeadline(comparison.previous_value, result.unit, result.currency)} in{" "}
            {formatRange(comparison.date_from, comparison.date_to)}.{" "}
          </>
        ) : comparison.status === "not_comparable" ? (
          `No comparison. ${comparison.reason} `
        ) : null}
        {formatRange(period.date_from, period.date_to)}. {modeLabel(result.execution_mode)} data.
      </p>
    </>
  );
}

function SectionView({ section, repeated }: { section: ReportSection; repeated: boolean }) {
  const { analysis, investigation } = section;
  return (
    <section className={section.author === "aion" ? "report-section border-l-2 border-[var(--accent)] pl-4" : "report-section"}>
      <h3 className="text-lg font-semibold tracking-tight">{section.heading}</h3>
      <p className="text-xs text-[var(--muted)]">{AUTHOR[section.author]}</p>
      <div className="mt-3 space-y-3 text-sm">
        {!section.available && section.kind !== "analysis" ? <p>Not available. {section.message}</p> : null}
        {section.kind === "analysis" && !repeated ? <Figure section={section} /> : null}
        {analysis && section.available ? (
          <>
            {analysis.result.series.length ? (
              <ChartView
                type={section.chart_type ?? "line"}
                label={section.heading}
                points={analysis.result.series}
                grain={analysis.query.time_granularity ?? null}
                previous={analysis.previous?.series}
                anomalies={section.chart_type === "line" ? (analysis.statistics.anomalies ?? []) : []}
                drivers={analysis.drivers}
                unit={analysis.result.unit}
                currency={analysis.result.currency}
              />
            ) : null}
            {analysis.insights.length ? (
              <ul className="list-disc space-y-1 pl-5">
                {analysis.insights.map((item) => (
                  <li key={item.id}>
                    {item.title}. <span className="text-[var(--muted)]">{item.basis}</span>
                  </li>
                ))}
              </ul>
            ) : null}
          </>
        ) : null}
        {investigation ? (
          <>
            <p className="text-[var(--muted)]">
              {investigation.reference}, {investigation.status.replaceAll("_", " ")}, {investigation.priority} priority.
              {investigation.demonstration ? " Demonstration record, not a real business decision." : ""}
            </p>
            {investigation.business_question ? <p>{investigation.business_question}</p> : null}
            <List title="Findings" items={investigation.findings.map((item) => item.statement)} />
            <List title="Decisions" items={investigation.decisions.map((item) => item.statement)} />
            <List title="Next steps" items={investigation.follow_ups.map((item) => item.description)} />
          </>
        ) : null}
        {section.attention.length ? (
          <ul className="divide-y divide-[var(--border)]">
            {section.attention.map((item) => (
              <li key={item.id} className="py-2">
                {item.title}
                <span className="block text-xs text-[var(--muted)]">{item.detail}</span>
              </li>
            ))}
          </ul>
        ) : null}
        {section.available && section.message ? <p>{section.message}</p> : null}
        {section.text ? <p className="max-w-prose leading-relaxed break-words whitespace-pre-wrap">{section.text}</p> : null}
      </div>
    </section>
  );
}

function List({ title, items }: { title: string; items: string[] }) {
  return (
    <div>
      <h4 className="font-medium">{title}</h4>
      {items.length ? (
        <ul className="mt-1 list-disc space-y-1 pl-5">
          {items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : (
        <p className="text-[var(--muted)]">None recorded.</p>
      )}
    </div>
  );
}

function Sources({ sections }: { sections: ReportSection[] }) {
  const used = new Map<string, { headings: string[]; lines: string[] }>();
  for (const item of sections) {
    const lines = [...item.evidence, ...item.limitations];
    if (!lines.length) continue;
    const entry = used.get(lines.join()) ?? { headings: [], lines };
    entry.headings.push(item.heading);
    used.set(lines.join(), entry);
  }
  if (!used.size) return null;
  return (
    <section className="border-t border-[var(--border)] pt-5">
      <h3 className="text-sm font-semibold">Evidence and limits</h3>
      <dl className="mt-2 space-y-3 text-xs text-[var(--muted)]">
        {[...used.values()].map((item) => (
          <div key={item.headings.join()} className="report-section">
            <dt className="font-medium text-[var(--text)]">{[...new Set(item.headings)].join(", ")}</dt>
            {item.lines.map((line) => (
              <dd key={line} className="break-words">{line}</dd>
            ))}
          </div>
        ))}
      </dl>
    </section>
  );
}
