"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import { addToReport } from "@/lib/report";

export function AddCaseToReport({ workspaceId, investigationId, title }: { workspaceId: string; investigationId: string; title: string }) {
  const [state, setState] = useState("Add to report");
  return (
    <Button
      onClick={() =>
        setState(
          addToReport(workspaceId, { kind: "investigation", investigation_id: investigationId, heading: title.slice(0, 160) })
            ? "Added to report"
            : "Report is full",
        )
      }
    >
      {state}
    </Button>
  );
}
