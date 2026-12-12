import Link from "next/link";
import { InvestigationView } from "@/components/investigation-view";
import { Badge } from "@/components/ui/badge";

export default function Nyc311InvestigationPage() {
  return (
    <div className="mx-auto max-w-5xl space-y-4 p-6">
      <div className="flex flex-wrap items-center gap-2">
        <Badge tone="warn">Legacy route</Badge>
        <Link href="/" className="text-sm text-[var(--accent)] hover:underline">
          Return to Cortex Aion
        </Link>
      </div>
      <div>
        <p className="text-[11px] uppercase tracking-[0.16em] text-[var(--muted)]">Historical academic workflow</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight">NYC 311 closure integrity</h1>
        <p className="mt-2 max-w-2xl text-sm text-[var(--muted)]">
          This route is preserved as legacy academic functionality. NYC 311 is not a default Cortex Aion workspace
          and is not part of the enterprise navigation.
        </p>
      </div>
      <InvestigationView />
    </div>
  );
}
