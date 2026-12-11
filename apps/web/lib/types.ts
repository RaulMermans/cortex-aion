export type CapabilityState =
  | "available"
  | "historical"
  | "demo"
  | "unavailable"
  | "planned";

export type ProvenanceKind =
  | "synthetic_demo"
  | "historical_documented"
  | "live_azure"
  | "unavailable"
  | "planned"
  | "n/a";

export type HealthResponse = {
  status: "ok";
  service: string;
  version: string;
};

export type ProviderStatus = {
  id: string;
  available: boolean;
  reason: string | null;
  detail: string | null;
};

export type SystemStatus = {
  environment: string;
  mode: string;
  version: string;
  api: "ready";
  azure_configured: boolean;
  data_provider: ProviderStatus;
  agent_provider: ProviderStatus;
};

export type Capability = {
  id: string;
  title: string;
  state: CapabilityState;
  provenance: ProvenanceKind;
  notes: string;
};

export type WorkspaceSummary = {
  id: string;
  title: string;
  kind: string;
  state: "active" | "historical" | "planned";
  notes: string;
};

export type InvestigationReport = {
  batch_records: number;
  silver_records: number;
  quarantine_records: number;
  closure_exceptions: number;
  other_exceptions: number;
  cases: InvestigationCase[];
  provenance: {
    mode: string;
    sources: unknown[];
    scope: string;
  };
};

export type InvestigationCase = {
  id: string;
  agency: string;
  title: string;
  affected: number;
  agency_total: number;
  exception_rate: number;
  categories: Record<string, number>;
  finding: string;
  recommendation: string;
  limitation: string;
  evidence: Record<string, string>[];
};
