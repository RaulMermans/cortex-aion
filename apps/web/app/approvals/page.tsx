import { EmptyState } from "@/components/empty-state";

export default function ApprovalsPage() {
  return (
    <EmptyState
      title="Approvals"
      sprint="10"
      description="Action approval queues are not implemented. Deny-by-default remains the policy."
    />
  );
}
