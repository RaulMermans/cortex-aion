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

export type DatasetAvailability =
  | "available"
  | "registered_not_connected"
  | "missing_local_file"
  | "unavailable";

export type DatasetSummary = {
  id: string;
  workspace_id: string;
  source_id: string;
  source_name: string;
  name: string;
  slug: string;
  description: string | null;
  format: string;
  classification: string;
  status: "active" | "archived";
  availability: DatasetAvailability;
  provenance_kind: string;
  current_version_id: string | null;
  current_version_number: number | null;
  row_count: number | null;
  column_count: number | null;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
};

export type CatalogStatistics = {
  dataset_count: number;
  available_count: number;
  registered_not_connected_count: number;
  archived_count: number;
  source_count: number;
};

export type DatasetCatalogResponse = {
  datasets: DatasetSummary[];
  statistics: CatalogStatistics;
};

export type ProvenanceSchema = {
  kind: string;
  notes: string;
  details: Record<string, unknown>;
};

export type VersionSummary = {
  id: string;
  version_number: number;
  schema_version: number;
  content_hash: string | null;
  size_bytes: number | null;
  row_count: number | null;
  column_count: number | null;
  storage_reference: string | null;
  original_filename: string | null;
  provenance: ProvenanceSchema;
  validation_status: string;
  availability: DatasetAvailability;
  created_at: string;
  is_current: boolean;
};

export type DatasetDetail = DatasetSummary & {
  current_version: VersionSummary | null;
  warnings: string[];
};

export type ColumnSchema = {
  id: string;
  name: string;
  ordinal: number;
  original_type: string | null;
  inferred_type: string;
  inference_origin: string;
  nullable: boolean | null;
  description: string | null;
  potential_identifier: boolean;
  inference_confidence: number | null;
  inference_notes: string | null;
};

export type SchemaResponse = {
  dataset_id: string;
  version_id: string;
  availability: DatasetAvailability;
  columns: ColumnSchema[];
  notes: string | null;
};

export type PreviewResponse = {
  page: number;
  page_size: number;
  total_rows: number;
  source_row_count: number;
  columns: string[];
  rows: Record<string, unknown>[];
};

export type ProfileColumn = {
  column: string;
  inferred_type: string;
  non_null_count: number;
  null_count: number;
  null_percentage: number | null;
  distinct_count: number;
  potential_identifier: boolean;
  statistics_kind: string;
  minimum: unknown;
  maximum: unknown;
  mean: number | null;
  median: number | null;
  common_values: { value: string; count: number }[] | null;
  common_values_suppressed?: boolean;
  suppression_reason?: string;
};

export type ProfileResponse = {
  status: string;
  scope: string;
  statistics_kind: string;
  computed_at: string | null;
  version_id: string;
  row_count: number | null;
  column_count: number | null;
  size_bytes: number | null;
  missing_value_count: number | null;
  duplicate_row_count: number | null;
  notes: string;
  columns: ProfileColumn[];
};

export type DataSourceSummary = {
  id: string;
  workspace_id: string;
  name: string;
  description: string | null;
  source_type: string;
  provider_kind: string;
  configuration: Record<string, unknown>;
  status: string;
  created_at: string;
  updated_at: string;
  dataset_count: number;
};

export type ContractSummary = {
  id: string;
  dataset_id: string;
  name: string;
  revision: number;
  rules: Record<string, unknown>[];
  created_at: string;
  updated_at: string;
  latest_validation: Record<string, unknown> | null;
};

export type SchemaDiff = {
  added: string[];
  removed: string[];
  type_changed: { column: string; from: string; to: string }[];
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
