export type FieldTier = "pro" | "enterprise" | "enterprise_atmosphere";

export type LeadStatus =
  | "new"
  | "not_contacted"
  | "contacted"
  | "interested"
  | "follow_up"
  | "converted"
  | "not_interested"
  | "invalid";

export type LeadPriority = "low" | "medium" | "high" | "urgent";

export type FieldStateKind =
  | "available"
  | "unavailable"
  | "not_investigated"
  | "restricted"
  | "error";

export interface FieldProvenance {
  state: FieldStateKind;
  source: string | null;
  checked_at: string | null;
  expires_at: string | null;
  confidence: number | null;
  verification_status: string | null;
}

export interface FieldTierSpec {
  key: FieldTier;
  label: string;
  cost_per_1000_usd: number;
  free_monthly_requests: number;
  fields: string[];
}

export interface ProviderPolicyGroup {
  group: string;
  retention: string;
  ttl_days: number | null;
  exportable: boolean;
}

export interface ProviderInfo {
  key: string;
  name: string;
  kind: string;
  enabled: boolean;
  configured: boolean;
  status_message: string | null;
  capabilities: {
    max_results_per_query: number;
    page_size: number;
    max_pages: number;
    supports_rectangle_restriction: boolean;
    supports_type_filter: boolean;
    field_tiers: FieldTierSpec[];
  };
  policy: {
    attribution: string;
    summary: string;
    field_groups: ProviderPolicyGroup[];
  };
}

export interface CategoryInfo {
  key: string;
  label: string;
  group: string;
  keywords: string[];
  provider_types: Record<string, string>;
}

export interface SearchAreaInput {
  id: string;
  type: "circle";
  center: { lat: number; lng: number };
  radius_m: number;
  label: string;
}

export interface PlannedCell {
  id: string;
  area_index: number;
  depth: number;
  size_m: number;
  bbox: {
    south: number;
    west: number;
    north: number;
    east: number;
  };
}

export interface SearchPlanResponse {
  provider: string;
  field_tier: FieldTier;
  initial_cell_m: number;
  cells: PlannedCell[];
  cells_count: number;
  area_km2: number;
  estimate: {
    requests: { min: number; expected: number; max: number };
    cost_usd: { min: number; expected: number; max: number };
    cost_per_1000_usd: number;
    free_monthly_requests: number;
    currency: string;
    assumptions: string[];
  };
  coverage_notes: string[];
  warnings: string[];
}

export interface LeadContact {
  contact_type: string;
  value: string;
  normalized_value: string;
  source: string;
  discovered_at: string;
  verification_status: string;
  confidence: number;
  is_primary: boolean;
}

export interface LeadNote {
  id: string;
  author_name: string;
  body: string;
  created_at: string;
}

export interface LeadActivity {
  id: string;
  actor_name: string;
  activity_type: string;
  summary: string;
  occurred_at: string;
}

export interface LeadRecord {
  id: string;
  business_id: string;
  external_id: string;
  provider: string;
  attribution: string;
  project_ids: string[];
  name: string;
  primary_category: string;
  categories: string[];
  description: string | null;
  address_full: string | null;
  city: string | null;
  state: string | null;
  country_code: string | null;
  postal_code: string | null;
  latitude: number | null;
  longitude: number | null;
  google_maps_url: string | null;
  phone_e164: string | null;
  phone_national: string | null;
  website_url: string | null;
  website_domain: string | null;
  primary_email: string | null;
  social_links: Record<string, string>;
  rating: number | null;
  reviews_count: number | null;
  price_level: number | null;
  opening_hours: { weekday_descriptions?: string[] } | null;
  current_open_status: boolean | null;
  business_status: string;
  attributes: Record<string, unknown>;
  field_status: Record<string, FieldProvenance>;
  completeness_score: number;
  verification_status: string;
  status: LeadStatus;
  priority: LeadPriority;
  tags: string[];
  assignee_id: string | null;
  assignee_name: string | null;
  follow_up_at: string | null;
  last_contacted_at: string | null;
  custom_fields: Record<string, unknown>;
  contacts: LeadContact[];
  notes: LeadNote[];
  activities: LeadActivity[];
  discovered_at: string;
  updated_at: string;
}

export interface SearchJobSummary {
  id: string;
  project_id: string;
  provider: string;
  field_tier: FieldTier;
  status: string;
  query_summary: string;
  areas_count: number;
  cells_total: number;
  cells_done: number;
  cells_subdivided: number;
  requests_made: number;
  results_raw: number;
  places_in_area: number;
  places_unique: number;
  places_new: number;
  duplicates_removed: number;
  actual_cost_usd: number;
  started_at: string;
  finished_at: string;
  warnings: string[];
}

export interface AnalyticsOverview {
  total_leads: number;
  new_leads?: number;
  with_phone: number;
  with_website: number;
  without_website: number;
  with_email: number;
  with_social: number;
  average_rating: number;
  average_completeness: number;
  by_category: { key: string; count: number }[];
  by_city: { city: string; count: number }[];
  by_status: { status: string; count: number }[];
  recent_jobs: SearchJobSummary[];
}

export interface ProjectSummary {
  id: string;
  name: string;
  description: string;
  color: string;
  created_at: string;
  leads_count: number;
}

export interface SavedSearchConfig {
  id: string;
  name: string;
  provider: string;
  category_key: string;
  keywords: string;
  field_tier: FieldTier;
  areas: {
    type: "circle";
    center: { lat: number; lng: number };
    radius_m: number;
    label: string;
  }[];
  filters: Record<string, unknown>;
}

export interface TeamMember {
  id: string;
  full_name: string;
  email: string;
  role: "owner" | "admin" | "manager" | "member" | "viewer";
  status: string;
  assigned_leads: number;
}
