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

export type EvidenceProvenance =
  | "locally_observed"
  | "historical_documented"
  | "synthetic_demonstration"
  | "verified_live"
  | "unavailable";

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
  mandatory?: boolean;
};

export type WorkspaceModuleState = ModuleDefinition & {
  enabled: boolean;
  mandatory: boolean;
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

export type TerminologyOverrides = {
  customer: string | null;
  transaction: string | null;
  location: string | null;
  offering: string | null;
};

export type DashboardWidget = {
  id: string;
  type:
    | "metric"
    | "metric_breakdown"
    | "quality_summary"
    | "connection_summary"
    | "recent_investigations"
    | "pending_approvals"
    | "metric_trend"
    | "metric_distribution"
    | "pipeline_summary"
    | "saved_views";
  metric_id: string | null;
  title: string | null;
};

export type PresetId = "executive" | "finance" | "operations" | "analyst";

export type DashboardConfiguration = {
  widgets: DashboardWidget[];
  preset?: PresetId | null;
};

export type WorkspaceConfiguration = {
  version: number;
  enabled_modules: string[];
  module_order: string[];
  data_provider: DataProviderRef;
  agent_provider: AgentProviderRef;
  metadata: Record<string, string>;
  preferences: { default_landing: string; density: "comfortable" | "compact" };
  enabled_actions: string[] | null;
  terminology: TerminologyOverrides;
  dashboard: DashboardConfiguration;
  onboarding: { skipped_steps: string[]; dismissed: boolean };
  template_id: string | null;
  template_version: number | null;
};

export type ResolvedTerminology = {
  customer: string;
  transaction: string;
  location: string;
  offering: string;
  source: Record<string, string>;
};

export type WorkspaceDisplayPreferences = {
  default_landing: string;
  density: "comfortable" | "compact";
  dashboard: DashboardConfiguration;
  source: "workspace" | "user";
};

export type WorkspaceTemplate = {
  id: string;
  version: number;
  name: string;
  description: string;
  industry: string;
  recommended_modules: string[];
  terminology: TerminologyOverrides;
  dashboard: DashboardConfiguration;
  suggested_source_categories: string[];
  onboarding_checklist: string[];
  ontology_suggestions: Record<string, string>[];
  synthetic_demo: boolean;
};

export type DashboardWidgetResult = {
  id: string;
  type: string;
  title: string;
  status: "ok" | "unavailable" | "empty" | "stale";
  message: string | null;
  provenance: string | null;
  payload: Record<string, unknown>;
};

export type AttentionItem = {
  id: string;
  kind: "data_quality" | "pipeline" | "connection" | "investigation" | "approval" | "definition";
  level: "error" | "warning" | "info";
  title: string;
  detail: string;
  route: string;
  provenance: string | null;
  count: number;
};

export type DashboardResponse = {
  workspace_id: string;
  widgets: DashboardWidgetResult[];
  preset: PresetId | null;
  presets: { id: PresetId; name: string; description: string; available: boolean; reason: string | null }[];
  period: AnalysisPeriod | null;
  period_note: string | null;
  attention: AttentionItem[];
  insights: Insight[];
  ontology_status: string;
  published_revision: number | null;
  configuration_source: "workspace" | "user";
};

export type OnboardingStep = {
  id: string;
  title: string;
  status: "complete" | "incomplete" | "skipped" | "blocked";
  detail: string;
  href: string | null;
  essential: boolean;
};

export type OnboardingResponse = {
  workspace_id: string;
  ready: boolean;
  dismissed: boolean;
  steps: OnboardingStep[];
};

export type SavedBusinessView = {
  id: string;
  kind: "analytical_view" | "entity_segment";
  name: string;
  workspace_id: string;
  ontology_revision_id: string;
  uses_current_revision: boolean;
  stale: boolean;
  notes: string[];
  href: string;
};

export type IntegrationHubItem = {
  provider_type: string;
  display_name: string;
  supported_capabilities: string[];
  configuration_status: string;
  verified_connectivity: string;
  last_verified_at: string | null;
  workspace_connections: { id: string; name: string; status: string; enabled: boolean }[];
  authorized_operations: string[];
  restrictions: string[];
  setup_requirements: string[];
  binding_ids: string[];
};

export type IntegrationHubResponse = {
  workspace_id: string;
  live_integrations_enabled: boolean;
  providers: IntegrationHubItem[];
  extension_notes: string[];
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
  terminology: ResolvedTerminology;
  user_preferences: WorkspaceDisplayPreferences;
};

export type PreferencesResponse = {
  identity_id: string;
  identity_name: string;
  preferred_workspace_id: string | null;
  preferred_workspace_slug: string | null;
};

export type BootstrapResponse = {
  /** The public demonstration profile. It only shapes the interface; the API enforces what is allowed. */
  public_demo?: boolean;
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

export type MappingStatus =
  | "validated"
  | "draft"
  | "needs_review"
  | "invalid"
  | "unavailable_for_validation";

export type PropertyMapping = {
  column_id: string;
  column_name: string | null;
  original_type: string | null;
  inferred_type: string | null;
  dataset_id: string;
  dataset_version_id: string;
  mapping_status: string;
  compatible: boolean | null;
};

export type OntologyProperty = {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  semantic_type: string;
  required: boolean;
  is_identifier: boolean;
  display_order: number;
  mapping: PropertyMapping | null;
};

export type DatasetMapping = {
  dataset_id: string;
  dataset_name: string | null;
  dataset_slug: string | null;
  dataset_version_id: string;
  version_number: number | null;
  current_version_id: string | null;
  newer_version_available: boolean;
  availability: string | null;
  mapping_status: string;
  schema_notes: string | null;
};

export type OntologyEntity = {
  id: string;
  slug: string;
  name: string;
  plural_name: string;
  description: string | null;
  icon: string;
  status: string;
  identity_property_id: string | null;
  identity_confirmed: boolean;
  mapping_status: string | null;
  dataset_id: string | null;
  properties: OntologyProperty[];
  dataset_mapping: DatasetMapping | null;
};

export type OntologyRelationship = {
  id: string;
  name: string;
  inverse_name: string | null;
  cardinality: string;
  source_entity_type_id: string;
  target_entity_type_id: string;
  source_property_id: string;
  target_property_id: string;
  description: string | null;
  status: string;
  validation_status: string;
  source_entity_name: string | null;
  target_entity_name: string | null;
};

export type OntologyMetric = {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  entity_type_id: string;
  entity_name: string | null;
  aggregation: string;
  measure_property_id: string | null;
  filters: Record<string, unknown>[];
  unit: string | null;
  currency_property_id: string | null;
  null_treatment: string;
  status: string;
  validation_status: string;
  definition_status: string;
  executable: boolean;
  execution_note: string;
};

export type ValidationFinding = {
  scope: "structural" | "mapping" | "data";
  status: "pass" | "fail" | "not_evaluated" | "unavailable";
  severity: "info" | "warning" | "error";
  message: string;
  entity_type_id: string | null;
  relationship_id: string | null;
  metric_id: string | null;
  dataset_version_id: string | null;
  counts: Record<string, number>;
  evaluated_at: string;
};

export type ValidationReport = {
  overall_status: "valid" | "invalid" | "unverified" | "needs_review";
  structural_status: string;
  mapping_status: string;
  data_status: string;
  findings: ValidationFinding[];
  evaluated_at: string;
  notes: string[];
};

export type OntologyGraphNode = {
  id: string;
  slug: string;
  name: string;
  mapping_status: string | null;
  identity_confirmed: boolean;
  status: string;
};

export type OntologyGraphEdge = {
  id: string;
  source: string;
  target: string;
  name: string;
  cardinality: string;
  validation_status: string;
};

export type OntologyGraph = {
  nodes: OntologyGraphNode[];
  edges: OntologyGraphEdge[];
};

export type OntologyRevision = {
  id: string;
  revision_number: number;
  validation_status: string;
  notes: string | null;
  published_by: string | null;
  published_at: string;
  snapshot?: Record<string, unknown>;
};

export type OntologyDocument = {
  id: string;
  workspace_id: string;
  name: string;
  description: string | null;
  current_revision: number;
  current_revision_id: string | null;
  working_draft: boolean;
  consumption_note: string;
  entities: OntologyEntity[];
  relationships: OntologyRelationship[];
  metrics: OntologyMetric[];
  created_at: string;
  updated_at: string;
};

export type AnalyticalFilter = {
  property_id: string;
  operator: string;
  value?: unknown;
};

export type AnalyticalQuery = {
  metric_id: string;
  ontology_revision_id?: string | null;
  group_by_property_ids?: string[];
  split_by_property_id?: string | null;
  filters?: AnalyticalFilter[];
  date_property_id?: string | null;
  date_from?: string | null;
  date_to?: string | null;
  time_granularity?: "day" | "week" | "month" | null;
  sort?: "value_asc" | "value_desc" | "key_asc" | "key_desc" | null;
  limit?: number | null;
};

export type SeriesPoint = {
  key: string;
  label: string;
  split: string | null;
  recorded_days: number | null;
  value: string | null;
  matching_row_count: number;
  null_count: number;
  evaluated_row_count: number;
  currency: string | null;
};

export type AnalyticalProvenance = {
  provider: string;
  ontology_revision_id: string | null;
  ontology_revision_number: number | null;
  entity_type_id: string | null;
  dataset_id: string | null;
  dataset_version_id: string | null;
  content_hash: string | null;
  provenance_kind: string | null;
  availability: string | null;
  workspace_kind: string | null;
  connection_id: string | null;
  source_resource: string | null;
  source_version: string | null;
  observed_at: string | null;
  data_from: string | null;
  data_through: string | null;
};

export type ExecutionMode =
  | "live"
  | "historical"
  | "synthetic"
  | "uploaded"
  | "definition_only"
  | "unavailable"
  | "blocked";

export type AnalyticalResult = {
  metric_id: string;
  metric_name: string | null;
  metric_slug: string | null;
  description: string | null;
  status: string;
  execution_mode: ExecutionMode;
  reason_code: string | null;
  truncated: boolean;
  evidence_reference: string | null;
  value: string | null;
  series: SeriesPoint[];
  unit: string | null;
  currency: string | null;
  aggregation: string | null;
  entity_type_id: string | null;
  ontology_revision_id: string | null;
  dataset_id: string | null;
  dataset_version_id: string | null;
  content_hash: string | null;
  applied_filters: Record<string, unknown>[];
  source_row_count: number | null;
  matching_row_count: number;
  evaluated_row_count: number;
  null_count: number;
  provenance: AnalyticalProvenance;
  computed_at: string;
  warnings: string[];
  message: string | null;
  definition_status: string | null;
  recorded_days: number | null;
  recorded_share: number | null;
};

export type PeriodPreset = "7d" | "28d" | "91d" | "364d" | "all";
export type CompareWith = "none" | "previous_period" | "previous_year";
export type ChartType = "kpi" | "line" | "bar" | "bar_horizontal" | "table" | "bar_stacked" | "heatmap";

export type AnalysisRequest = AnalyticalQuery & {
  period?: PeriodPreset | null;
  compare?: CompareWith;
  drivers_property_id?: string | null;
  population?: "series" | "records";
};

export type AnalysisPeriod = {
  date_from: string | null;
  date_to: string | null;
  days: number | null;
  data_from: string | null;
  data_through: string | null;
};

export type Comparison = {
  status: "ok" | "not_requested" | "not_comparable";
  basis: CompareWith;
  reason: string | null;
  date_from: string | null;
  date_to: string | null;
  previous_value: string | null;
  change: string | null;
  change_pct: number | null;
  limitations: string[];
};

export type Drivers = {
  status: "ok" | "unavailable";
  message: string | null;
  property_id: string;
  property_name: string;
  additive: boolean;
  groups: { key: string; current: string | null; previous: string | null; change: string | null; share_of_total: number | null }[];
};

export type SeriesAnomaly = {
  key: string;
  label: string;
  split: string | null;
  value: number;
  expected: number;
  times_typical: number;
};

export type StatisticsBlock = {
  status: "ok" | "insufficient_data" | "unsupported";
  message: string | null;
  population: string | null;
  summary: Record<string, number | null> | null;
  histogram: { from: number; to: number; count: number }[];
  moving_window: number | null;
  moving_average: { key: string; value: number }[];
  trend: Record<string, number | string | null> | null;
  anomalies: SeriesAnomaly[] | null;
  anomaly_note: string | null;
  excluded_partial: string[];
};

export type Insight = {
  id: string;
  type: "period_change" | "unusual_observation" | "largest_driver" | "concentration" | "reporting_gap";
  title: string;
  metric_id: string;
  metric_name: string | null;
  observed: string;
  basis: string;
  method: string;
  query: AnalyticalQuery;
  execution_mode: ExecutionMode;
  source: string | null;
  observed_at: string;
  limitations: string[];
};

export type AnalysisResponse = {
  result: AnalyticalResult;
  period: AnalysisPeriod;
  comparison: Comparison;
  previous: AnalyticalResult | null;
  drivers: Drivers | null;
  statistics: StatisticsBlock;
  insights: Insight[];
  query: AnalyticalQuery;
};

export type RelationshipResponse = {
  status: "ok" | "insufficient_data" | "unavailable";
  message: string | null;
  x: AnalyticalResult;
  y: AnalyticalResult;
  points: { key: string; label: string; x: number; y: number }[];
  unmatched: number;
  correlation: number | null;
  reading: string | null;
  limitations: string[];
};

/** What a metric widget carries: the canonical result plus the answers around it. */
export type MetricPayload = AnalyticalResult & {
  query: AnalyticalQuery;
  comparison: Comparison;
  previous_series: SeriesPoint[];
  drivers: Drivers | null;
  statistics: StatisticsBlock;
  dimension: string | null;
};

export type ReportItem = (
  | { kind: "analysis"; query: AnalysisRequest; chart_type: ChartType; note?: string }
  | { kind: "investigation"; investigation_id: string }
  | { kind: "operations" }
  | { kind: "note"; text: string }
  | { kind: "aion"; message_id: string }
) & { heading?: string };

export type ReportSection = {
  kind: ReportItem["kind"];
  author: "calculated" | "recorded" | "person" | "aion";
  heading: string;
  available: boolean;
  message: string | null;
  text: string | null;
  chart_type: ChartType | null;
  analysis: AnalysisResponse | null;
  investigation: {
    id: string;
    reference: string;
    status: string;
    priority: string;
    business_question: string | null;
    demonstration: boolean;
    findings: { statement: string; assessment: string }[];
    decisions: { statement: string; status: string; rationale: string | null }[];
    follow_ups: { description: string; status: string }[];
  } | null;
  attention: AttentionItem[];
  evidence: string[];
  limitations: string[];
};

export type ReportDocument = {
  workspace_id: string;
  workspace_name: string;
  title: string;
  objective: string | null;
  period: string | null;
  generated_at: string;
  data_kinds: string[];
  sections: ReportSection[];
};

export type CompatibleProperty = {
  id: string;
  name: string;
  slug: string;
  semantic_type: string;
};

export type PublishedMetric = {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  entity_type_id: string;
  entity_name: string | null;
  aggregation: string;
  measure_property_id: string | null;
  filters: Record<string, unknown>[];
  unit: string | null;
  currency_property_id: string | null;
  null_treatment: string;
  definition_status: string;
  executable: boolean;
  status: string;
  execution_mode: ExecutionMode;
  availability_reason: string | null;
  ontology_revision_id: string | null;
  source_rows: number | null;
  compatible_dimensions: CompatibleProperty[];
  compatible_date_properties: CompatibleProperty[];
};

export type OverviewResponse = {
  workspace_id: string;
  ontology_status: "published" | "unpublished";
  ontology_revision_id: string | null;
  published_revision: number | null;
  kpis: AnalyticalResult[];
  featured: AnalyticalResult | null;
  readiness: string[];
  next_action: string | null;
};

export type AnalyticalView = {
  id: string;
  workspace_id: string;
  owner_identity_id: string;
  slug: string;
  name: string;
  description: string | null;
  metric_id: string;
  ontology_revision_id: string;
  current_revision_id: string | null;
  uses_current_revision: boolean;
  query: AnalyticalQuery;
  chart_type: ChartType;
  status: string;
  created_at: string;
  updated_at: string;
};

export type DrilldownResponse = PreviewResponse & {
  warnings?: string[];
  matching_row_count?: number;
  dataset_id?: string;
  dataset_version_id?: string;
  ontology_revision_id?: string;
  metric_id?: string;
};

export type EntityReadiness =
  | "available"
  | "unmapped"
  | "unverified"
  | "invalid_identity"
  | "invalid_mapping"
  | "registered_not_connected"
  | "missing_local_data"
  | "unavailable"
  | "unpublished"
  | "archived";

export type EntityPropertyDescriptor = {
  id: string;
  slug: string;
  name: string;
  semantic_type: string;
  required: boolean;
  is_identifier: boolean;
  display_order: number;
  mapped: boolean;
  column_name: string | null;
  column_id: string | null;
};

export type EntityProvenance = {
  provider: string;
  dataset_id: string | null;
  dataset_name: string | null;
  dataset_version_id: string | null;
  content_hash: string | null;
  availability: string | null;
  provenance_kind: string | null;
  mapping_status: string | null;
  ontology_revision_id: string | null;
  ontology_revision_number: number | null;
};

export type PublishedEntity = {
  id: string;
  slug: string;
  name: string;
  plural_name: string;
  description: string | null;
  icon: string;
  identity_property_id: string | null;
  identity_confirmed: boolean;
  display_property_id: string | null;
  activity_date_property_id: string | null;
  readiness: EntityReadiness;
  readiness_reason: string | null;
  record_count: number | null;
  ontology_revision_id: string | null;
  properties: EntityPropertyDescriptor[];
  provenance: EntityProvenance;
  default_visible_property_ids: string[];
  warnings: string[];
};

export type EntityCatalog = {
  workspace_id: string;
  status: string;
  ontology_revision_id: string | null;
  published_revision: number | null;
  entities: PublishedEntity[];
  message: string | null;
};

export type SemanticPropertyValue = {
  property_id: string;
  slug: string;
  name: string;
  semantic_type: string;
  value: unknown;
  formatted: string | null;
  status: "ok" | "null" | "unmapped" | "unavailable";
  column_name: string | null;
};

export type SemanticRecord = {
  workspace_id: string;
  ontology_revision_id: string;
  entity_type_id: string;
  entity_slug: string;
  record_identity: string | null;
  display_label: string | null;
  properties: SemanticPropertyValue[];
  dataset_id: string | null;
  dataset_version_id: string | null;
  provenance: EntityProvenance;
  availability: string;
  navigable: boolean;
  warnings: string[];
};

export type RecordQueryResponse = {
  entity: PublishedEntity;
  records: SemanticRecord[];
  page: number;
  page_size: number;
  total: number;
  source_row_count: number;
  skipped_identity_count: number;
  duplicate_identity_count: number;
  availability: string;
  warnings: string[];
};

export type RelationshipSummary = {
  relationship_id: string;
  name: string;
  inverse_name: string | null;
  direction: "forward" | "inverse";
  cardinality: string;
  source_entity_type_id: string;
  target_entity_type_id: string;
  other_entity_type_id: string;
  other_entity_slug: string;
  other_entity_name: string;
  related_count: number | null;
  status: string;
  provenance: EntityProvenance;
  warnings: string[];
};

export type TimelineEntry = {
  occurred_on: string | null;
  date_unknown: boolean;
  date_property_id: string;
  date_property_name: string;
  entity_type_id: string;
  entity_slug: string;
  entity_name: string;
  record_identity: string | null;
  display_label: string | null;
  summary: string | null;
  dataset_id: string | null;
  dataset_version_id: string | null;
  provenance: EntityProvenance;
};

export type ContextualMetric = {
  metric_id: string;
  name: string;
  slug: string;
  status: string;
  value: string | null;
  currency: string | null;
  unit: string | null;
  message: string | null;
  entity_type_id: string | null;
  scope: string;
};

export type RecordDetail = {
  record: SemanticRecord;
  entity: PublishedEntity;
  relationships: RelationshipSummary[];
  contextual_metrics: ContextualMetric[];
  timeline: TimelineEntry[];
  limitations: string[];
};

export type RelatedQueryResponse = {
  relationship: RelationshipSummary;
  records: SemanticRecord[];
  page: number;
  page_size: number;
  total: number | null;
  warnings: string[];
};

export type ObjectSearchHit = {
  entity_type_id: string;
  entity_slug: string;
  entity_name: string;
  record_identity: string;
  display_label: string;
  secondary_label: string | null;
  workspace_id: string;
  ontology_revision_id: string;
  href: string;
};

export type EntitySegment = {
  id: string;
  workspace_id: string;
  owner_identity_id: string;
  slug: string;
  name: string;
  description: string | null;
  entity_type_id: string;
  ontology_revision_id: string;
  current_revision_id: string | null;
  uses_current_revision: boolean;
  compatible: boolean;
  compatibility_notes: string[];
  filters: AnalyticalFilter[];
  search: string | null;
  sort_property_id: string | null;
  sort_dir: "asc" | "desc";
  visible_property_ids: string[];
  status: string;
  created_at: string;
  updated_at: string;
};

export type AgentEntityContext = {
  workspace_id: string;
  ontology_revision_id: string;
  active_module: string;
  entity_type_id: string;
  entity_slug: string;
  record_identity: string;
  display_label: string | null;
  available_relationships: Record<string, unknown>[];
  available_contextual_metrics: Record<string, unknown>[];
  provenance_references: Record<string, unknown>[];
  limitations: string[];
  agent_status: string;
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

export type EvidenceRef = {
  provenance: EvidenceProvenance;
  source: string | null;
  notes: string | null;
  details: Record<string, unknown>;
};

export type OpsAssetRef = {
  kind: string;
  id?: string | null;
  name: string;
  slug?: string | null;
  notes?: string | null;
};

export type PipelineSummary = {
  id: string;
  workspace_id: string;
  name: string;
  description: string | null;
  provider_kind: string;
  category: string;
  external_reference: string | null;
  provenance: EvidenceRef;
  status: string;
  latest_run_status: string | null;
  latest_run_id: string | null;
  latest_run_completed_at: string | null;
  provider_availability: string;
  source_assets: OpsAssetRef[];
  output_assets: OpsAssetRef[];
};

export type PipelineTopology = {
  nodes: { id: string; label: string; kind: string; description?: string | null }[];
  edges: { id: string; source: string; target: string; dependency_type: string }[];
  notes: string[];
};

export type PipelineDetail = PipelineSummary & {
  topology: PipelineTopology;
  limitations: string[];
};

export type PipelineRunSummary = {
  id: string;
  workspace_id: string;
  pipeline_id: string;
  pipeline_name: string;
  run_key: string;
  status: string;
  started_at: string | null;
  completed_at: string | null;
  duration_ms: number | null;
  provenance: EvidenceRef;
  source_reference: string | null;
};

export type PipelineRunDetail = PipelineRunSummary & {
  stages: { node_id: string; label: string; status: string; notes?: string | null }[];
  input_stats: Record<string, unknown>;
  output_stats: Record<string, unknown>;
  quality_observations: Record<string, unknown>[];
  limitations: string[];
};

export type LineageGraph = {
  nodes: {
    id: string;
    kind: string;
    label: string;
    href: string | null;
    provenance: EvidenceProvenance;
    status: string | null;
    details: Record<string, unknown>;
  }[];
  edges: { id: string; source: string; target: string; edge_type: string; label: string }[];
  selected_id: string | null;
  upstream: string[];
  downstream: string[];
  limitations: string[];
  truncated: boolean;
};

export type QualityRuleResult = {
  contract_id: string;
  contract_name: string;
  dataset_id: string;
  dataset_name: string;
  dataset_slug: string;
  version_id: string | null;
  rule_id: string;
  kind: string;
  column: string | null;
  status: string;
  violation_count: number | null;
  evaluated_record_count: number | null;
  evaluated_at: string | null;
  evaluation_scope: string | null;
  provenance: EvidenceProvenance;
  source_reference: string | null;
  description: string | null;
};

export type QuarantineEvidence = {
  kind: string;
  title: string;
  record_count: number | null;
  accessible: boolean;
  provenance: EvidenceProvenance;
  source_reference: string | null;
  notes: string;
  dataset_id: string | null;
  hub_href: string | null;
};

export type ConnectedSourceQuality = {
  dataset_id: string;
  dataset_name: string;
  availability: string;
  state: string;
  last_observed_at: string | null;
  failure_category: string | null;
  source_version: string | null;
  data_through: string | null;
  notes: string;
};

export type QualityOverview = {
  datasets_total: number;
  datasets_with_profiles: number;
  datasets_without_profiles: number;
  contracts_defined: number;
  latest_validations: number;
  rules_evaluated: number;
  rules_passed: number;
  rules_failed: number;
  rules_not_evaluated: number;
  mapping_observations: number;
  denominators: Record<string, string>;
  rules: QualityRuleResult[];
  quarantine: QuarantineEvidence[];
  schema_changes: Record<string, unknown>[];
  connected_sources: ConnectedSourceQuality[];
  limitations: string[];
};

export type FreshnessStatus = {
  dataset_id: string;
  dataset_name: string;
  dataset_slug: string;
  policy_id: string | null;
  state: string;
  basis: string | null;
  evaluated_at: string;
  observed_at: string | null;
  age_seconds: number | null;
  expected_interval_seconds: number | null;
  warning_threshold_seconds: number | null;
  provenance: EvidenceProvenance;
  notes: string;
};

export type OperationalAlert = {
  id: string;
  title: string;
  severity: string;
  category: string;
  resource_kind: string;
  resource_id: string | null;
  resource_label: string | null;
  evidence_reference: string | null;
  evaluated_at: string | null;
  provenance: EvidenceProvenance;
  recommended_action: string;
  acknowledged: boolean;
  acknowledged_at: string | null;
  acknowledged_by: string | null;
  active: boolean;
};

export type ProviderHealthItem = {
  id: string;
  title: string;
  implementation_status: string;
  configuration_status: string;
  connectivity: string;
  last_observed: string | null;
  provenance: EvidenceProvenance;
  notes: string;
};

export type ObservedRuns = {
  sources: {
    connection_id: string;
    name: string;
    provenance: EvidenceProvenance;
    state: string;
    last_observed_at: string | null;
    message: string | null;
  }[];
  runs: {
    observation_id: string;
    connection_id: string;
    pipeline_name: string;
    run_id: string;
    status: string;
    started_at: string | null;
    completed_at: string | null;
    duration_ms: number | null;
    error: string | null;
    observed_at: string;
    provenance: EvidenceProvenance;
  }[];
};

export type OperationsOverview = {
  pipelines: number;
  runs_with_evidence: number;
  latest_outcomes: PipelineRunSummary[];
  quality_failed_rules: number;
  active_alerts: number;
  freshness_unknown: number;
  azure_live: boolean;
  observed: ObservedRuns;
  provenance_notes: string[];
};

export type OpsObservation = {
  id: string;
  category: string;
  title: string;
  description: string;
  severity: string;
  observed_at: string | null;
  value: Record<string, unknown>;
  provenance: string;
  evidence_reference: string | null;
};

export type InvestigationStatus = "open" | "investigating" | "awaiting_evidence" | "resolved" | "archived";
export type InvestigationPriority = "low" | "medium" | "high" | "critical";
export type InvestigationCategory =
  | "business_performance"
  | "data_quality"
  | "operational_issue"
  | "customer_intelligence"
  | "data_availability"
  | "general";

export type EvidenceAttachPayload = {
  kind: string;
  title?: string;
  resource_id?: string;
  query?: AnalyticalQuery;
  dataset_id?: string;
  version_id?: string;
  contract_id?: string;
  entity_type_id?: string;
  record_identity?: string;
  relationship_id?: string;
  ontology_revision_id?: string;
  pipeline_id?: string;
  run_id?: string;
  observation_id?: string;
  alert_id?: string;
  asset_id?: string;
  note?: string;
  source_reference?: string;
  limitations?: string[];
};

export type EvidenceItem = {
  id: string;
  investigation_id: string;
  kind: string;
  title: string;
  source_reference: string | null;
  provenance: EvidenceProvenance;
  captured_at: string;
  observed_at: string | null;
  evaluated_at: string | null;
  ontology_revision_id: string | null;
  dataset_version_id: string | null;
  snapshot: Record<string, unknown>;
  limitations: string[];
  content_hash: string | null;
  user_provided: boolean;
  source_available: boolean;
  created_by: string;
  href: string | null;
};

export type Hypothesis = {
  id: string;
  investigation_id: string;
  statement: string;
  status: string;
  supporting_evidence_ids: string[];
  contradicting_evidence_ids: string[];
  assessment_notes: string | null;
  demonstration: boolean;
  created_at: string;
  updated_at: string;
};

export type Finding = {
  id: string;
  investigation_id: string;
  statement: string;
  evidence_ids: string[];
  limitations: string | null;
  assessment: string;
  created_by: string;
  demonstration: boolean;
  created_at: string;
};

export type Decision = {
  id: string;
  investigation_id: string;
  statement: string;
  rationale: string | null;
  alternatives: string | null;
  uncertainty: string | null;
  evidence_ids: string[];
  status: string;
  supersedes_id: string | null;
  recorded_by: string;
  demonstration: boolean;
  recorded_at: string;
};

export type FollowUp = {
  id: string;
  investigation_id: string;
  description: string;
  assigned_identity: string | null;
  status: string;
  due_date: string | null;
  decision_id: string | null;
  demonstration: boolean;
  created_at: string;
  completed_at: string | null;
};

export type ActivityEvent = {
  id: string;
  investigation_id: string;
  event_type: string;
  actor: string;
  resource_kind: string | null;
  resource_id: string | null;
  summary: string;
  created_at: string;
};

export type InvestigationSummary = {
  id: string;
  workspace_id: string;
  reference: string;
  title: string;
  category: InvestigationCategory;
  priority: InvestigationPriority;
  status: InvestigationStatus;
  owner_identity: string | null;
  created_by: string;
  demonstration: boolean;
  evidence_count: number;
  created_at: string;
  updated_at: string;
  closed_at: string | null;
};

export type InvestigationDetail = InvestigationSummary & {
  description: string | null;
  business_question: string | null;
  outcome_statement: string | null;
  limitations: string | null;
  no_decision_reason: string | null;
  evidence: EvidenceItem[];
  hypotheses: Hypothesis[];
  findings: Finding[];
  decisions: Decision[];
  follow_ups: FollowUp[];
  activity: ActivityEvent[];
};

export type InvestigationListResponse = {
  investigations: InvestigationSummary[];
  total: number;
  open_count: number;
  resolved_count: number;
};

export type AgentInvestigationContext = {
  workspace_id: string;
  investigation_id: string;
  investigation_reference: string;
  business_question: string | null;
  status: InvestigationStatus;
  priority: InvestigationPriority;
  ontology_revision_references: string[];
  evidence_references: Record<string, unknown>[];
  hypotheses: Record<string, unknown>[];
  findings: Record<string, unknown>[];
  limitations: string[];
  decisions: Record<string, unknown>[];
  follow_up_references: Record<string, unknown>[];
  available_capabilities: string[];
  agent_status: string;
  untrusted_user_text: boolean;
  notes: string;
  evidence_included_count?: number;
  evidence_total_count?: number;
  evidence_truncated?: boolean;
  additional_evidence_path?: string | null;
};

export type AgentResourceAttachment = {
  resource_type:
    | "none"
    | "metric"
    | "analytical_query"
    | "entity_type"
    | "entity_record"
    | "dataset"
    | "dataset_version"
    | "pipeline"
    | "pipeline_run"
    | "quality_contract"
    | "operational_observation"
    | "investigation"
    | "ontology_revision";
  resource_id?: string | null;
  ontology_revision_id?: string | null;
  dataset_version_id?: string | null;
  entity_type_id?: string | null;
  record_identity?: string | null;
  relationship_id?: string | null;
  relationship_direction?: "forward" | "inverse" | null;
  metric_id?: string | null;
  dataset_id?: string | null;
  pipeline_id?: string | null;
  investigation_id?: string | null;
  label?: string | null;
  query?: AnalyticalQuery | null;
  compare?: CompareWith;
  point_key?: string | null;
  point_split?: string | null;
};

export type AgentToolDefinition = {
  name: string;
  description: string;
  required_capability: string;
  read_only: boolean;
  mutation: boolean;
};

export type AgentStatusResponse = {
  application_available: boolean;
  foundry_connected: boolean;
  harness_enabled: boolean;
  provider: { id: string; available: boolean; reason: string | null; detail: string | null };
  tools: AgentToolDefinition[];
  limitations: string[];
  pending_integration: string[];
  development_mode: boolean;
  foundry_tools_enabled?: boolean;
  streaming?: string;
};

export type AssembledContext = {
  workspace: {
    workspace_id: string;
    workspace_name: string;
    workspace_slug: string;
    actor_identity: string;
    active_module: string;
    provider_status: string;
    harness_enabled: boolean;
    available_capabilities: string[];
  };
  semantic: {
    published_ontology_revision: string | null;
    published_revision_number: number | null;
    relevant_entity_types: Record<string, unknown>[];
    relevant_metric_definitions: Record<string, unknown>[];
    relevant_relationships: Record<string, unknown>[];
    status: string;
    limitations: string[];
  };
  resource: {
    selected_resource_type: string;
    selected_resource_reference: string | null;
    dataset_version: string | null;
    ontology_revision_id: string | null;
    relevant_evidence: Record<string, unknown>[];
    limitations: string[];
    truncated: boolean;
  };
  freshness: Record<string, string>;
  control: Record<string, unknown>;
  untrusted?: Record<string, unknown>;
};

export type ConversationSummary = {
  id: string;
  workspace_id: string;
  owner_identity: string;
  title: string;
  status: "active" | "archived";
  provider_mode: string;
  created_at: string;
  updated_at: string;
  archived_at: string | null;
  message_count: number;
};

export type MessageCitation = {
  evidence_id: string;
  verified: boolean;
  kind?: string | null;
  title?: string | null;
  provenance?: string | null;
  ontology_revision_id?: string | null;
  dataset_version_id?: string | null;
};

export type ConversationMessage = {
  id: string;
  conversation_id: string;
  role: "user" | "assistant" | "system";
  content: string;
  delivery_status: string;
  turn_id: string | null;
  created_at: string;
  demonstration: boolean;
  citations?: MessageCitation[];
};

export type ExecutionEvent = {
  id: string;
  turn_id: string;
  sequence: number;
  event_type: string;
  tool_name: string | null;
  status: string;
  metadata: Record<string, unknown>;
  created_at: string;
};

export type AgentTurn = {
  id: string;
  conversation_id: string;
  user_message_id: string;
  provider_mode: string;
  status: string;
  harness_scenario: string | null;
  started_at: string;
  completed_at: string | null;
  error_code: string | null;
  error_detail: string | null;
  context: AssembledContext;
  events: ExecutionEvent[];
  demonstration: boolean;
  evidence_references?: Record<string, unknown>[];
};

export type ConversationDetail = ConversationSummary & {
  messages: ConversationMessage[];
  turns: AgentTurn[];
};

export type ConnectionStatus =
  | "not_configured"
  | "unverified"
  | "verifying"
  | "operational"
  | "degraded"
  | "unavailable"
  | "disabled";

export type BindingSummary = {
  id: string;
  name: string;
  provider_type: string;
  capabilities: string[];
  eligible_resources: string[];
  compute_sensitive: boolean;
  origin: string;
  configured: boolean;
  notes: string | null;
};

export type ConnectionSummary = {
  id: string;
  workspace_id: string;
  name: string;
  provider_type: string;
  binding_id: string;
  status: ConnectionStatus;
  enabled: boolean;
  agent_access: boolean;
  capabilities: string[];
  authorized_resources: string[];
  last_verified_at: string | null;
  last_verified_stale: boolean;
  compute_sensitive: boolean;
  labelled_synthetic: boolean;
  readiness: {
    capability: string;
    state: string;
    last_observed_at: string | null;
    stale: boolean;
    failure_category: string | null;
    notes: string | null;
  }[];
  configuration_revision: number;
  updated_at: string;
};

export type ConnectionDetail = ConnectionSummary & {
  policy: {
    agent_access: boolean;
    capabilities: string[];
    authorized_resources: string[];
    max_duration_ms: number;
    max_result_bytes: number;
    max_rows: number;
    read_only: boolean;
  };
  binding: BindingSummary;
  last_success: Record<string, unknown> | null;
  last_failure: Record<string, unknown> | null;
  observations: {
    id: string;
    capability: string;
    outcome: string;
    failure_category: string | null;
    duration_ms: number | null;
    observed_at: string;
    stale: boolean;
    notes: string | null;
  }[];
  limitations: string[];
};

export type IntegrationAsset = {
  id: string;
  kind: string;
  name: string;
  qualified_name: string;
  authorized: boolean;
  parent_id: string | null;
  notes: string | null;
  provenance: string;
  columns?: Record<string, unknown>[];
  metadata?: Record<string, unknown>;
};

export type ToolResult = {
  tool_name: string;
  execution_id: string;
  status: string;
  data: Record<string, unknown>;
  evidence_references: Record<string, unknown>[];
  provenance: string | null;
  limitations: string[];
  truncated: boolean;
  computed_at: string;
};

export type PolicyCheck = {
  code: string;
  passed: boolean;
  detail: string;
};

export type PolicyDecision = {
  action_id: string;
  can_propose: boolean;
  can_approve: boolean;
  can_dry_run: boolean;
  can_execute: boolean;
  deny_by_default: boolean;
  restrictions: string[];
  checks: PolicyCheck[];
  risk: string | null;
  requires_approval: boolean;
  execution_category: string | null;
};

export type ActionDefinition = {
  id: string;
  version: string;
  display_name: string;
  description: string;
  kind: string;
  risk: string;
  execution_category: string;
  required_capabilities: string[];
  required_provider_types: string[];
  requires_approval: boolean;
  supports_dry_run: boolean;
  enabled: boolean;
  input_schema: Record<string, unknown>;
  policy: PolicyDecision;
};

export type ProposalOriginClaim = {
  kind: "user" | "investigation" | "agent_context" | "agent_event" | "system";
  investigation_id?: string | null;
  conversation_id?: string | null;
  turn_id?: string | null;
  event_id?: string | null;
  quality_contract_id?: string | null;
  pipeline_id?: string | null;
};

export type ProposalEvidenceRef = {
  kind: string;
  id: string;
  label?: string | null;
};

export type ProposalCreateRequest = {
  action_id: string;
  payload: Record<string, unknown>;
  justification: string;
  origin?: ProposalOriginClaim;
  evidence?: ProposalEvidenceRef[];
  connection_id?: string | null;
};

export type ProposalSummary = {
  id: string;
  workspace_id: string;
  action_id: string;
  action_version: string;
  action_name: string;
  origin: string;
  status: string;
  risk: string;
  requester_id: string;
  justification: string;
  validation_outcome: string;
  execution_outcome: string | null;
  demonstration: boolean;
  created_at: string;
  updated_at: string;
  decided_at: string | null;
};

export type ProposalDetail = ProposalSummary & {
  origin_ref: Record<string, unknown>;
  payload: Record<string, unknown>;
  payload_hash: string;
  revision: number;
  submitted_revision: number | null;
  submitted_payload_hash: string | null;
  evidence: ProposalEvidenceRef[];
  policy: PolicyDecision;
  provider_type: string | null;
  connection_id: string | null;
  validation: { outcome: string; eligible_for_approval: boolean; eligible_for_execution: boolean; checks: PolicyCheck[]; notes: string[] } | null;
  validated_revision: number | null;
  executed_resource_id: string | null;
  decision_rationale: string | null;
  decided_by: string | null;
  allowed_transitions: string[];
};

export type ProposalListResponse = {
  proposals: ProposalSummary[];
  total: number;
};

export type GovernanceAuditEvent = {
  id: string;
  workspace_id: string;
  proposal_id: string | null;
  actor_id: string;
  category: string;
  outcome: string;
  action_id: string | null;
  summary: string;
  context: Record<string, unknown>;
  created_at: string;
};

export type GovernanceOverview = {
  pending_count: number;
  blocked_count: number;
  recent_decisions: ProposalSummary[];
  enabled_actions: ActionDefinition[];
  connection_restrictions: string[];
  recent_activity: GovernanceAuditEvent[];
};
