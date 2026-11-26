import type {
  AnalyticsOverview,
  CategoryInfo,
  FieldTier,
  LeadRecord,
  ProjectSummary,
  ProviderInfo,
  SavedSearchConfig,
  SearchAreaInput,
  SearchJobSummary,
  SearchPlanResponse,
  TeamMember,
} from "./types";

export const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL || "";

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const msg =
      data?.error?.message || `API Error (${res.status} ${res.statusText})`;
    throw new Error(msg);
  }
  return data as T;
}

export async function fetchMeta(): Promise<{
  app_name: string;
  version: string;
  mode: "demo" | "live";
  discovery_providers: string[];
  default_provider: string;
  limits: { max_radius_m: number; max_areas_per_search: number; min_cell_m: number };
}> {
  return apiFetch("/api/v1/meta");
}

export async function fetchProviders(): Promise<{ items: ProviderInfo[] }> {
  return apiFetch("/api/v1/providers");
}

export async function fetchCategories(): Promise<{
  items: CategoryInfo[];
  groups: string[];
}> {
  return apiFetch("/api/v1/categories");
}

export async function planSearch(payload: {
  provider: string;
  category_key: string | null;
  keywords: string | null;
  field_tier: FieldTier;
  areas: Omit<SearchAreaInput, "id">[];
  initial_cell_m?: number | null;
}): Promise<SearchPlanResponse> {
  return apiFetch("/api/v1/search/plan", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function executeSearch(payload: {
  provider: string;
  project_id?: string;
  category_key: string | null;
  keywords: string | null;
  field_tier: FieldTier;
  areas: Omit<SearchAreaInput, "id">[];
  initial_cell_m?: number | null;
  max_cells_to_execute?: number;
}): Promise<{ job: SearchJobSummary; leads: LeadRecord[] }> {
  return apiFetch("/api/v1/search/execute", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchLeads(params?: Record<string, string | number | boolean | undefined>): Promise<{
  items: LeadRecord[];
  total: number;
  page: number;
  page_size: number;
}> {
  const qs = new URLSearchParams();
  if (params) {
    for (const [k, v] of Object.entries(params)) {
      if (v !== undefined && v !== "") {
        qs.set(k, String(v));
      }
    }
  }
  const query = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch(`/api/v1/leads${query}`);
}

export async function updateLead(
  leadId: string,
  patch: Partial<Pick<LeadRecord, "status" | "priority" | "assignee_id" | "follow_up_at" | "tags">>
): Promise<LeadRecord> {
  return apiFetch(`/api/v1/leads/${leadId}`, {
    method: "PATCH",
    body: JSON.stringify(patch),
  });
}

export async function addLeadNote(
  leadId: string,
  body: string,
  author_name = "Khalid Al-Mansoor"
): Promise<LeadRecord> {
  return apiFetch(`/api/v1/leads/${leadId}/notes`, {
    method: "POST",
    body: JSON.stringify({ body, author_name }),
  });
}

export async function bulkUpdateLeads(payload: {
  lead_ids: string[];
  action: "update_status" | "set_priority" | "assign" | "add_tag" | "delete";
  value?: string;
}): Promise<{ affected: number; action: string }> {
  return apiFetch("/api/v1/leads/bulk", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchProjects(): Promise<{
  items: ProjectSummary[];
  saved_configs: SavedSearchConfig[];
}> {
  return apiFetch("/api/v1/projects");
}

export async function runEnrichment(payload: {
  lead_ids?: string[];
  only_with_website: boolean;
  discover_emails: boolean;
  discover_socials: boolean;
  discover_domain_info: boolean;
}): Promise<{
  job_id: string;
  leads_processed: number;
  emails_discovered: number;
  socials_discovered: number;
  domains_inspected: number;
  leads: LeadRecord[];
}> {
  return apiFetch("/api/v1/enrichment/run", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function generateExport(payload: {
  format: "csv" | "json" | "xlsx" | "pdf";
  preset: "all" | "selected" | "with_phone" | "with_website" | "without_website";
  lead_ids?: string[];
  columns?: string[];
}): Promise<{
  export_id: string;
  format: string;
  filename: string;
  row_count: number;
  included_columns: string[];
  excluded_policy_columns: string[];
  policy_notices: string[];
  content: string;
  mime_type: string;
}> {
  return apiFetch("/api/v1/exports/generate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export async function fetchAnalytics(): Promise<AnalyticsOverview> {
  return apiFetch("/api/v1/analytics/overview");
}

export async function fetchTeam(): Promise<{
  workspace: {
    id: string;
    name: string;
    slug: string;
    plan: string;
    region: string;
  };
  members: TeamMember[];
}> {
  return apiFetch("/api/v1/team");
}
