import { fetchJson, sendForm, sendJson } from "@/lib/api";
import type {
  ContractSummary,
  DatasetCatalogResponse,
  DatasetDetail,
  DataSourceSummary,
  PreviewResponse,
  ProfileResponse,
  SchemaDiff,
  SchemaResponse,
  VersionSummary,
} from "@/lib/types";

export function catalogPath(workspaceId: string, includeArchived = false) {
  const suffix = includeArchived ? "?include_archived=true" : "";
  return `/api/v1/workspaces/${workspaceId}/datasets${suffix}`;
}

export function fetchCatalog(workspaceId: string, includeArchived = false) {
  return fetchJson<DatasetCatalogResponse>(catalogPath(workspaceId, includeArchived));
}

export function fetchDataset(workspaceId: string, datasetId: string) {
  return fetchJson<DatasetDetail>(`/api/v1/workspaces/${workspaceId}/datasets/${datasetId}`);
}

export function fetchSources(workspaceId: string) {
  return fetchJson<{ sources: DataSourceSummary[] }>(`/api/v1/workspaces/${workspaceId}/sources`);
}

export function fetchSchema(workspaceId: string, datasetId: string, versionId?: string) {
  const query = versionId ? `?version_id=${encodeURIComponent(versionId)}` : "";
  return fetchJson<SchemaResponse>(`/api/v1/workspaces/${workspaceId}/datasets/${datasetId}/schema${query}`);
}

export function fetchProfile(workspaceId: string, datasetId: string, versionId?: string) {
  const query = versionId ? `?version_id=${encodeURIComponent(versionId)}` : "";
  return fetchJson<ProfileResponse>(`/api/v1/workspaces/${workspaceId}/datasets/${datasetId}/profile${query}`);
}

export function fetchVersions(workspaceId: string, datasetId: string) {
  return fetchJson<{ versions: VersionSummary[] }>(
    `/api/v1/workspaces/${workspaceId}/datasets/${datasetId}/versions`,
  );
}

export function fetchContracts(workspaceId: string, datasetId: string) {
  return fetchJson<{ contracts: ContractSummary[] }>(
    `/api/v1/workspaces/${workspaceId}/datasets/${datasetId}/contracts`,
  );
}

export function previewDataset(
  workspaceId: string,
  datasetId: string,
  body: Record<string, unknown>,
) {
  return sendJson<PreviewResponse>(
    `/api/v1/workspaces/${workspaceId}/datasets/${datasetId}/preview`,
    "POST",
    body,
  );
}

export function importDataset(workspaceId: string, form: FormData) {
  return sendForm<DatasetDetail>(`/api/v1/workspaces/${workspaceId}/datasets/import`, form);
}

export function addDatasetVersion(workspaceId: string, datasetId: string, form: FormData) {
  return sendForm<VersionSummary>(
    `/api/v1/workspaces/${workspaceId}/datasets/${datasetId}/versions`,
    form,
  );
}

export function compareVersions(workspaceId: string, datasetId: string, left: string, right: string) {
  return fetchJson<SchemaDiff>(
    `/api/v1/workspaces/${workspaceId}/datasets/${datasetId}/versions/compare?left=${left}&right=${right}`,
  );
}

export function formatUnknown(value: number | string | null | undefined) {
  if (value === null || value === undefined || value === "") return "Unknown";
  return String(value);
}

export function availabilityLabel(value: string) {
  if (value === "available") return "Available";
  if (value === "registered_not_connected") return "Registered, not connected";
  if (value === "missing_local_file") return "Missing local file";
  return "Unavailable";
}
