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

export type ModuleDefinition = {
  id: string;
  display_name: string;
  description: string;
  navigation_group: "workspace" | "data" | "agentic";
  route: string;
  icon: string;
  implementation_status: "implemented" | "planned";
  required_capabilities: string[];
  configurable: boolean;
  always_available: boolean;
};

export type WorkspaceModuleState = ModuleDefinition & {
  enabled: boolean;
  availability: "enabled" | "disabled" | "planned" | "unavailable";
  availability_reason: string | null;
};

export type DataProviderRef = {
  kind:
    | "not_configured"
    | "configured_unverified"
    | "explicit_demo"
    | "historical_evidence"
    | "unavailable"
    | "verified_available";
  reference: string | null;
  notes: string | null;
};

export type AgentProviderRef = {
  kind: "not_configured" | "configured_unverified";
  project_reference: string | null;
};

export type WorkspaceConfiguration = {
  version: number;
  enabled_modules: string[];
  data_provider: DataProviderRef;
  agent_provider: AgentProviderRef;
  metadata: Record<string, string>;
  preferences: { default_landing: "overview" | "settings" };
};

export type ProviderReadiness = {
  kind: string;
  label: string;
  connected: boolean;
  notes: string;
};

export type WorkspaceSummary = {
  id: string;
  slug: string;
  name: string;
  description: string | null;
  industry: string;
  kind: string;
  status: "active" | "archived";
  icon: string;
  accent_color: string;
  short_label: string | null;
  configuration_version: number;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
  role: string | null;
};

export type WorkspaceDetail = WorkspaceSummary & {
  configuration: WorkspaceConfiguration;
  modules: WorkspaceModuleState[];
  data_provider: ProviderReadiness;
  agent_provider: ProviderReadiness;
  seed_key: string | null;
};

export type PreferencesResponse = {
  identity_id: string;
  identity_name: string;
  preferred_workspace_id: string | null;
  preferred_workspace_slug: string | null;
};

export type BootstrapResponse = {
  identity_id: string;
  identity_name: string;
  preferred_workspace_id: string | null;
  preferred_workspace_slug: string | null;
  default_workspace_slug: string | null;
  workspaces: WorkspaceSummary[];
  modules: ModuleDefinition[];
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

export type WorkspaceCreatePayload = {
  name: string;
  slug: string;
  industry: string;
  description?: string;
  kind?: "enterprise" | "synthetic" | "general";
  template: "general" | "retail" | "hospitality" | "blank";
  visual?: {
    icon: string;
    accent_color: string;
    short_label?: string;
  };
  enabled_modules?: string[];
};
