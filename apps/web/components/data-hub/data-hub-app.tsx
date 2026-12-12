"use client";

import { DataHubCatalog } from "@/components/data-hub/catalog";
import { DatasetDetailView } from "@/components/data-hub/dataset-detail";
import { OnboardWizard } from "@/components/data-hub/onboard-wizard";
import { SourcePanel } from "@/components/data-hub/source-panel";
import { useWorkspaceContext } from "@/lib/workspace-context";

export function DataHubApp({ route }: { route: string }) {
  const { state } = useWorkspaceContext();
  if (state.kind !== "ready") return null;
  const rest = route.replace(/^data\/hub\/?/, "");
  const segments = rest ? rest.split("/") : [];
  if (segments[0] === "new") return <OnboardWizard />;
  if (segments[0] === "sources") return <SourcePanel />;
  if (segments[0]) return <DatasetDetailView datasetId={segments[0]} />;
  return <DataHubCatalog />;
}
