export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export type Organization = {
  id: string;
  name: string;
  slug: string;
  currency_code: string;
};

export type Asset = {
  id: string;
  organization_id: string;
  slug: string;
  name: string;
  category: string;
  brand_slug: string | null;
  logo_url: string | null;
  purpose: string;
  owner: string | null;
  business_consequence: string;
  zone: string;
  criticality: number;
  internet_exposed: boolean;
  remote_vendor_access: boolean;
  vendor_access_mode: string;
  mfa_enabled: boolean | null;
  backups_tested: boolean | null;
  access_reviewed: boolean | null;
  logging_enabled: boolean | null;
  admin_accounts_separated: boolean | null;
  created_at: string;
  updated_at: string;
};

export type AssetCreate = {
  organization_id: string;
  slug: string;
  name: string;
  category: string;
  brand_slug?: string | null;
  logo_url?: string | null;
  purpose: string;
  owner?: string | null;
  business_consequence: string;
  zone: string;
  criticality: number;
  internet_exposed: boolean;
  remote_vendor_access: boolean;
};

export type Connection = {
  id: string;
  source_asset_id: string;
  target_asset_id: string;
  relationship_type: string;
  remote_access: boolean;
  always_on: boolean;
  approved: boolean | null;
  mfa_enabled: boolean | null;
  encrypted: boolean | null;
  notes: string;
  created_at: string;
};

export type ConnectionCreate = Omit<Connection, "id" | "created_at">;

export type Finding = {
  id: string;
  asset_id: string | null;
  connection_id: string | null;
  subject_key: string;
  title: string;
  rationale: string;
  recommendation: string;
  score: number;
  priority: "Act now" | "Next up" | "Plan a fix" | "Keep an eye on it" | "Good to know";
  status: string;
  evaluated_at: string;
};

export type CurrencyImpact = {
  currency_code: string;
  batch_count: number;
  issue_count: number;
  open_issue_count: number;
  gross_loss_amount: string;
  recovered_value_amount: string;
  net_loss_amount: string;
  extra_costs_amount: string;
  estimated_total_impact_amount: string;
};

export type OperationsSummary = {
  batch_count: number;
  issue_count: number;
  open_issue_count: number;
  by_currency: CurrencyImpact[];
};

export type OperationalBatch = {
  id: string;
  organization_id: string;
  reference: string;
  name: string;
  workflow_stage: string;
  business_unit: string;
  description: string;
  estimated_value: string | null;
  currency_code: string;
  status: string;
  planned_at: string | null;
  notes: string;
  created_at: string;
};

export type OperationalIssue = {
  id: string;
  organization_id: string;
  batch_id: string | null;
  asset_id: string | null;
  risk_finding_id: string | null;
  title: string;
  issue_type: string;
  description: string;
  workflow_stage: string;
  direct_loss_amount: string;
  recovered_value_amount: string;
  extra_costs_amount: string;
  currency_code: string;
  status: string;
  occurred_at: string | null;
  created_at: string;
};

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      ...(init?.body ? { "Content-Type": "application/json" } : {}),
      ...init?.headers,
    },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: string } | null;
    throw new Error(body?.detail ?? `API request failed (${response.status})`);
  }
  return response.json() as Promise<T>;
}

function organizationQuery(organizationId?: string): string {
  return organizationId ? `?organization_id=${encodeURIComponent(organizationId)}` : "";
}

export const getOrganizations = () => request<Organization[]>("/api/organizations");
export const getAssets = (organizationId?: string) =>
  request<Asset[]>(`/api/assets${organizationQuery(organizationId)}`);
export const createAsset = (asset: AssetCreate) =>
  request<Asset>("/api/assets", { method: "POST", body: JSON.stringify(asset) });
export const getConnections = (organizationId?: string) =>
  request<Connection[]>(`/api/connections${organizationQuery(organizationId)}`);
export const createConnection = (connection: ConnectionCreate) =>
  request<Connection>("/api/connections", { method: "POST", body: JSON.stringify(connection) });
export const getFindings = (organizationId?: string) =>
  request<Finding[]>(`/api/findings${organizationQuery(organizationId)}`);
export const getOperationsSummary = (organizationId?: string) =>
  request<OperationsSummary>(`/api/operations/summary${organizationQuery(organizationId)}`);
export const getOperationalBatches = (organizationId?: string) =>
  request<OperationalBatch[]>(`/api/operations/batches${organizationQuery(organizationId)}`);
export const getOperationalIssues = (organizationId?: string) =>
  request<OperationalIssue[]>(`/api/operations/issues${organizationQuery(organizationId)}`);
