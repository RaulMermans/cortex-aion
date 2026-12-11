import { Badge } from "@/components/ui/badge";

export function EmptyState({
  title,
  description,
  sprint,
}: {
  title: string;
  description: string;
  sprint: string;
}) {
  return (
    <section className="max-w-xl rounded-lg border border-[var(--border)] bg-[var(--surface)] p-6">
      <div className="mb-3 flex items-center gap-2">
        <Badge tone="muted">Not operational</Badge>
        <Badge tone="neutral">Planned · Sprint {sprint}</Badge>
      </div>
      <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
      <p className="mt-2 text-sm leading-6 text-[var(--muted)]">{description}</p>
      <p className="mt-4 text-sm text-[var(--muted)]">
        This route exists so navigation is real. No simulated metrics, agents or pipelines run here.
      </p>
    </section>
  );
}
