import Link from "next/link";
import { Badge } from "@/components/ui/badge";

export default function InvestigationsPage() {
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold tracking-tight">Investigations</h1>
      <p className="max-w-2xl text-sm text-[var(--muted)]">
        Sprint 01 preserves the NYC 311 closure-integrity review. A general investigation center is Sprint 08.
      </p>
      <article className="max-w-xl rounded-lg border border-[var(--border)] bg-[var(--surface)] p-4">
        <div className="flex items-center gap-2">
          <h2 className="font-medium">NYC 311 closure integrity</h2>
          <Badge tone="accent">demo</Badge>
        </div>
        <p className="mt-2 text-sm text-[var(--muted)]">
          Identify incomplete closure records in a bounded batch. Synthetic fixture unless Azure mode is set.
        </p>
        <Link href="/investigations/nyc311" className="mt-3 inline-block text-sm text-[var(--accent)] hover:underline">
          Open investigation
        </Link>
      </article>
    </div>
  );
}
