import { EmptyState } from "@/components/empty-state";

export default function PipelinesPage() {
  return (
    <EmptyState
      title="Pipelines"
      sprint="07"
      description="Status surfaces for Track A runs. This app does not execute ADF or Databricks jobs."
    />
  );
}
