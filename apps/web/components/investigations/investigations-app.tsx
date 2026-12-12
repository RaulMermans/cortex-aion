"use client";

import { InvestigationsHub } from "@/components/investigations/investigations-hub";
import { InvestigationWorkspace } from "@/components/investigations/investigation-workspace";

export function InvestigationsApp({ route }: { route: string }) {
  const rest = route.replace(/^investigations\/?/, "");
  if (!rest) return <InvestigationsHub />;
  return <InvestigationWorkspace investigationId={rest} />;
}
