import { OverviewBoard } from "@/components/overview-board";

export default function OverviewPage() {
  return (
    <div className="space-y-5">
      <div>
        <p className="text-[11px] uppercase tracking-[0.16em] text-[var(--muted)]">Operating system</p>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight">Cortex Aion</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-[var(--muted)]">
          Your entire business. One intelligent operating system. This local workspace surfaces environment
          status and the existing NYC 311 investigation. Other modules are routed but not operational yet.
        </p>
      </div>
      <OverviewBoard />
    </div>
  );
}
