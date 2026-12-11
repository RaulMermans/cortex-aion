import { InvestigationView } from "@/components/investigation-view";

export default function Nyc311InvestigationPage() {
  return (
    <div className="space-y-4">
      <div>
        <p className="text-[11px] uppercase tracking-[0.16em] text-[var(--muted)]">Operational assurance</p>
        <h1 className="mt-1 text-2xl font-semibold tracking-tight">Closure integrity review</h1>
        <p className="mt-2 max-w-2xl text-sm text-[var(--muted)]">
          Identify incomplete closure records, inspect evidence and export a review. NYC 311 is a public
          demonstration domain, not a customer engagement.
        </p>
      </div>
      <InvestigationView />
    </div>
  );
}
