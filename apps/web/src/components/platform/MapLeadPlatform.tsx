"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  BarChart3,
  Building2,
  CheckCircle2,
  Compass,
  Download,
  ExternalLink,
  Filter,
  FolderKanban,
  Globe,
  Grid,
  KeyRound,
  Layers,
  Mail,
  MapPin,
  Phone,
  Play,
  Plus,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Star,
  Trash2,
  Users,
} from "lucide-react";
import { AppShell, type NavSection } from "@/components/layout/AppShell";
import {
  EGYPT_PRESETS,
  GeographicSearchMap,
} from "@/components/map/GeographicSearchMap";
import { LeadInspectorDialog } from "@/components/leads/LeadInspectorDialog";
import { LeadsDataTable } from "@/components/leads/LeadsDataTable";
import {
  addLeadNote,
  bulkUpdateLeads,
  createProject,
  createSavedSearchConfig,
  downloadExport,
  executeSearch,
  fetchAnalytics,
  fetchCategories,
  fetchExportHistory,
  fetchLeads,
  fetchMeta,
  fetchProjects,
  fetchProviders,
  fetchTeam,
  planSearch,
  runEnrichment,
  updateLead,
  type ExportDownloadResult,
  type ExportFormat,
  type ExportHistoryItem,
  type ExportPreset,
} from "@/lib/api";
import type {
  AnalyticsOverview,
  CategoryInfo,
  FieldTier,
  LeadRecord,
  LeadStatus,
  PlannedCell,
  ProjectSummary,
  ProviderInfo,
  SavedSearchConfig,
  SearchAreaInput,
  SearchJobSummary,
  SearchPlanResponse,
  TeamMember,
} from "@/lib/types";

interface MapLeadPlatformProps {
  initialSection?: NavSection;
}

const DEFAULT_CATEGORIES: CategoryInfo[] = [
  {
    key: "dentist",
    label: "Dentists & Dental Clinics",
    group: "Healthcare",
    keywords: ["dentist", "dental clinic", "طبيب اسنان"],
    provider_types: { google_places: "dentist" },
  },
  {
    key: "dermatologist",
    label: "Dermatologists & Skin Clinics",
    group: "Healthcare",
    keywords: ["dermatologist", "skin clinic", "طبيب جلدية"],
    provider_types: { google_places: "doctor" },
  },
  {
    key: "cardiologist",
    label: "Cardiologists & Heart Clinics",
    group: "Healthcare",
    keywords: ["cardiologist", "heart clinic", "طبيب قلب"],
    provider_types: { google_places: "doctor" },
  },
  {
    key: "clinic",
    label: "Medical Clinics & Centers",
    group: "Healthcare",
    keywords: ["medical clinic", "polyclinic", "عيادة طبية"],
    provider_types: { google_places: "medical_lab" },
  },
  {
    key: "hospital",
    label: "Hospitals",
    group: "Healthcare",
    keywords: ["hospital", "مستشفى"],
    provider_types: { google_places: "hospital" },
  },
  {
    key: "pharmacy",
    label: "Pharmacies",
    group: "Healthcare",
    keywords: ["pharmacy", "صيدلية"],
    provider_types: { google_places: "pharmacy" },
  },
];

const EXPORTABLE_COLUMNS: { key: string; label: string; defaultOn: boolean }[] = [
  { key: "external_id", label: "Place / Business ID", defaultOn: true },
  { key: "name", label: "Business Name", defaultOn: true },
  { key: "primary_category", label: "Category", defaultOn: true },
  { key: "address_full", label: "Full Address", defaultOn: true },
  { key: "city", label: "City", defaultOn: true },
  { key: "state", label: "Governorate / State", defaultOn: true },
  { key: "country_code", label: "Country", defaultOn: true },
  { key: "phone_e164", label: "Phone (International E.164)", defaultOn: true },
  { key: "phone_national", label: "Phone (National)", defaultOn: false },
  { key: "website_url", label: "Website URL (Clickable)", defaultOn: true },
  { key: "primary_email", label: "Email Address", defaultOn: true },
  { key: "social_links", label: "Social Links", defaultOn: true },
  { key: "rating", label: "Average Rating", defaultOn: true },
  { key: "reviews_count", label: "Total Reviews", defaultOn: true },
  { key: "business_status", label: "Business Status", defaultOn: true },
  { key: "google_maps_url", label: "Google Maps URL (Clickable)", defaultOn: true },
  { key: "completeness_score", label: "Completeness Score %", defaultOn: true },
  { key: "status", label: "CRM Lead Status", defaultOn: true },
  { key: "priority", label: "Priority", defaultOn: true },
  { key: "tags", label: "Tags", defaultOn: true },
  { key: "assignee_name", label: "Assigned Team Member", defaultOn: true },
  { key: "discovered_at", label: "Collected Timestamp (UTC)", defaultOn: true },
  { key: "provider", label: "Data Source", defaultOn: true },
];

export function MapLeadPlatform({
  initialSection = "discover",
}: MapLeadPlatformProps) {
  const [activeSection, setActiveSection] =
    useState<NavSection>(initialSection);
  const [mode, setMode] = useState<"demo" | "live">("demo");
  const [apiConnected, setApiConnected] = useState<boolean>(true);
  const [initialLoading, setInitialLoading] = useState<boolean>(true);

  // Catalog & Workspace State
  const [providers, setProviders] = useState<ProviderInfo[]>([]);
  const [categories, setCategories] =
    useState<CategoryInfo[]>(DEFAULT_CATEGORIES);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [savedConfigs, setSavedConfigs] = useState<SavedSearchConfig[]>([]);
  const [teamMembers, setTeamMembers] = useState<TeamMember[]>([]);
  const [analytics, setAnalytics] = useState<AnalyticsOverview | null>(null);

  // Discovery Search Configuration State
  const [selectedProvider, setSelectedProvider] = useState<string>("demo");
  const [selectedProjectId, setSelectedProjectId] = useState<string>(
    "proj-cairo-healthcare"
  );
  const [selectedCategory, setSelectedCategory] = useState<string>("dentist");
  const [customKeywords, setCustomKeywords] = useState<string>(
    "dental implant clinic"
  );
  const [fieldTier, setFieldTier] = useState<FieldTier>("enterprise");
  const [areas, setAreas] = useState<SearchAreaInput[]>([
    {
      id: "area-1",
      type: "circle",
      center: { lat: 30.0444, lng: 31.2357 },
      radius_m: 10000,
      label: "Central Cairo",
    },
  ]);
  const [activeAreaIndex, setActiveAreaIndex] = useState<number>(0);

  // Plan & Execution Telemetry
  const [planResult, setPlanResult] = useState<SearchPlanResponse | null>(null);
  const [planning, setPlanning] = useState<boolean>(false);
  const [executing, setExecuting] = useState<boolean>(false);
  const [lastJob, setLastJob] = useState<SearchJobSummary | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  // Leads & Filtering State
  const [leads, setLeads] = useState<LeadRecord[]>([]);
  const [selectedLeadIds, setSelectedLeadIds] = useState<Set<string>>(
    new Set()
  );
  const [inspectedLead, setInspectedLead] = useState<LeadRecord | null>(null);

  // Filter Bar Controls
  const [searchQuery, setSearchQuery] = useState<string>("");
  const [filterCategory, setFilterCategory] = useState<string>("");
  const [filterStatus, setFilterStatus] = useState<string>("");
  const [filterProjectId, setFilterProjectId] = useState<string>("");
  const [filterWebsite, setFilterWebsite] = useState<
    "all" | "with_website" | "without_website"
  >("all");
  const [filterPhone, setFilterPhone] = useState<"all" | "with_phone">("all");
  const [filterMinRating, setFilterMinRating] = useState<number>(0);
  const [filterMinCompleteness, setFilterMinCompleteness] = useState<number>(0);

  // Project & Config Creation State
  const [newProjectName, setNewProjectName] = useState<string>("");
  const [newProjectDesc, setNewProjectDesc] = useState<string>("");
  const [savingConfigName, setSavingConfigName] = useState<string>("");
  const [showSaveConfigBar, setShowSaveConfigBar] = useState<boolean>(false);

  // Enrichment & Export State
  const [enriching, setEnriching] = useState<boolean>(false);
  const [enrichmentSummary, setEnrichmentSummary] = useState<{
    job_id: string;
    leads_processed: number;
    emails_discovered: number;
    socials_discovered: number;
    notice?: string | null;
  } | null>(null);
  const [exportFormat, setExportFormat] = useState<ExportFormat>("xlsx");
  const [exportPreset, setExportPreset] = useState<ExportPreset>("all");
  const [exportProjectId, setExportProjectId] = useState<string>(
    "proj-cairo-healthcare"
  );
  const [exportColumns, setExportColumns] = useState<Set<string>>(
    () =>
      new Set(
        EXPORTABLE_COLUMNS.filter((c) => c.defaultOn).map((c) => c.key)
      )
  );
  const [exporting, setExporting] = useState<boolean>(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const [lastExportResult, setLastExportResult] =
    useState<ExportDownloadResult | null>(null);
  const [exportHistory, setExportHistory] = useState<ExportHistoryItem[]>([]);

  // Load Initial Metadata, Catalog, Leads & Analytics
  const loadWorkspaceData = useCallback(async () => {
    setInitialLoading(true);
    try {
      const [
        metaRes,
        provRes,
        catRes,
        leadsRes,
        projRes,
        analyticsRes,
        teamRes,
        expHistRes,
      ] = await Promise.all([
        fetchMeta(),
        fetchProviders(),
        fetchCategories(),
        fetchLeads({ page_size: 250 }),
        fetchProjects(),
        fetchAnalytics(),
        fetchTeam(),
        fetchExportHistory().catch(() => ({ items: [] })),
      ]);
      setApiConnected(true);
      setMode(metaRes.mode);
      setProviders(provRes.items);
      if (catRes.items.length > 0) setCategories(catRes.items);
      setLeads(leadsRes.items);
      setProjects(projRes.items);
      setSavedConfigs(projRes.saved_configs);
      setAnalytics(analyticsRes);
      setTeamMembers(teamRes.members);
      setExportHistory(expHistRes.items);
    } catch {
      setApiConnected(false);
    } finally {
      setInitialLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadWorkspaceData();
  }, [loadWorkspaceData]);

  // Automatically recompute Adaptive Quadtree Search Plan whenever areas, provider, or tier change
  const refreshSearchPlan = useCallback(async () => {
    if (areas.length === 0) return;
    setPlanning(true);
    setErrorMessage(null);
    try {
      const plan = await planSearch({
        provider: selectedProvider,
        category_key: selectedCategory || null,
        keywords: customKeywords || null,
        field_tier: fieldTier,
        areas: areas.map(({ center, radius_m, label }) => ({
          type: "circle",
          center,
          radius_m,
          label,
        })),
      });
      setPlanResult(plan);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Failed to compute search plan"
      );
    } finally {
      setPlanning(false);
    }
  }, [areas, selectedProvider, selectedCategory, customKeywords, fieldTier]);

  useEffect(() => {
    void refreshSearchPlan();
  }, [refreshSearchPlan]);

  // Execute Discovery Search
  const handleRunDiscovery = async () => {
    setExecuting(true);
    setErrorMessage(null);
    try {
      const res = await executeSearch({
        provider: selectedProvider,
        project_id: selectedProjectId,
        category_key: selectedCategory || null,
        keywords: customKeywords || null,
        field_tier: fieldTier,
        areas: areas.map(({ center, radius_m, label }) => ({
          type: "circle",
          center,
          radius_m,
          label,
        })),
        max_cells_to_execute: 12,
      });
      setLastJob(res.job);
      const [leadsRes, analyticsRes, projRes] = await Promise.all([
        fetchLeads({ page_size: 250 }),
        fetchAnalytics(),
        fetchProjects(),
      ]);
      setLeads(leadsRes.items);
      setAnalytics(analyticsRes);
      setProjects(projRes.items);
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : "Discovery search failed"
      );
    } finally {
      setExecuting(false);
    }
  };

  // Filtered Leads for Table & Map
  const filteredLeads = useMemo(() => {
    return leads.filter((lead) => {
      if (searchQuery.trim()) {
        const q = searchQuery.toLowerCase();
        const matchName = lead.name.toLowerCase().includes(q);
        const matchAddr = (lead.address_full || "").toLowerCase().includes(q);
        const matchCity = (lead.city || "").toLowerCase().includes(q);
        if (!matchName && !matchAddr && !matchCity) return false;
      }
      if (filterCategory && lead.primary_category !== filterCategory) {
        return false;
      }
      if (filterStatus && lead.status !== filterStatus) {
        return false;
      }
      if (filterProjectId && !lead.project_ids.includes(filterProjectId)) {
        return false;
      }
      if (filterWebsite === "with_website" && !lead.website_url) {
        return false;
      }
      if (filterWebsite === "without_website" && lead.website_url) {
        return false;
      }
      if (filterPhone === "with_phone" && !lead.phone_e164) {
        return false;
      }
      if (
        filterMinRating > 0 &&
        (lead.rating === null || lead.rating < filterMinRating)
      ) {
        return false;
      }
      if (
        filterMinCompleteness > 0 &&
        lead.completeness_score < filterMinCompleteness
      ) {
        return false;
      }
      return true;
    });
  }, [
    leads,
    searchQuery,
    filterCategory,
    filterStatus,
    filterProjectId,
    filterWebsite,
    filterPhone,
    filterMinRating,
    filterMinCompleteness,
  ]);

  // Selection & CRM Update Handlers
  const toggleSelectLead = (id: string) => {
    setSelectedLeadIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const toggleSelectAllVisible = () => {
    setSelectedLeadIds((prev) => {
      const allVisibleSelected =
        filteredLeads.length > 0 &&
        filteredLeads.every((l) => prev.has(l.id));
      if (allVisibleSelected) return new Set();
      return new Set(filteredLeads.map((l) => l.id));
    });
  };

  const handleUpdateSingleLead = async (
    leadId: string,
    patch: Partial<
      Pick<LeadRecord, "status" | "priority" | "assignee_id" | "tags">
    >
  ) => {
    const updated = await updateLead(leadId, patch);
    setLeads((prev) => prev.map((l) => (l.id === leadId ? updated : l)));
    if (inspectedLead?.id === leadId) setInspectedLead(updated);
  };

  const handleAddLeadNote = async (leadId: string, body: string) => {
    const updated = await addLeadNote(leadId, body);
    setLeads((prev) => prev.map((l) => (l.id === leadId ? updated : l)));
    if (inspectedLead?.id === leadId) setInspectedLead(updated);
  };

  const handleBulkAction = async (
    action: "update_status" | "set_priority" | "assign" | "add_tag" | "delete",
    value?: string
  ) => {
    const ids = Array.from(selectedLeadIds);
    if (ids.length === 0) return;
    await bulkUpdateLeads({ lead_ids: ids, action, value });
    if (action === "delete") {
      setSelectedLeadIds(new Set());
    }
    const [leadsRes, analyticsRes] = await Promise.all([
      fetchLeads({ page_size: 250 }),
      fetchAnalytics(),
    ]);
    setLeads(leadsRes.items);
    setAnalytics(analyticsRes);
  };

  const handleRunEnrichment = async () => {
    setEnriching(true);
    try {
      const ids =
        selectedLeadIds.size > 0 ? Array.from(selectedLeadIds) : undefined;
      const res = await runEnrichment({
        lead_ids: ids,
        only_with_website: true,
        discover_emails: true,
        discover_socials: true,
        discover_domain_info: true,
      });
      setEnrichmentSummary({
        job_id: res.job_id,
        leads_processed: res.leads_processed,
        emails_discovered: res.emails_discovered,
        socials_discovered: res.socials_discovered,
        notice: res.notice ?? null,
      });
      const [leadsRes, analyticsRes] = await Promise.all([
        fetchLeads({ page_size: 250 }),
        fetchAnalytics(),
      ]);
      setLeads(leadsRes.items);
      setAnalytics(analyticsRes);
    } finally {
      setEnriching(false);
    }
  };

  const toggleExportColumn = (key: string) => {
    setExportColumns((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  };

  const handleGenerateExport = async () => {
    setExportError(null);
    setExporting(true);
    try {
      const ids =
        exportPreset === "selected" ? Array.from(selectedLeadIds) : undefined;
      if (exportPreset === "selected" && (!ids || ids.length === 0)) {
        throw new Error(
          "Select at least one lead in the Lead Database before exporting the 'Selected Leads' preset."
        );
      }
      const cols = EXPORTABLE_COLUMNS.map((c) => c.key).filter((k) =>
        exportColumns.has(k)
      );
      if (cols.length === 0) {
        throw new Error("Select at least one column to include in the export.");
      }
      const filters =
        exportPreset === "filtered"
          ? {
              q: searchQuery.trim() || undefined,
              category: filterCategory || undefined,
              status: filterStatus || undefined,
              has_phone: filterPhone === "with_phone" ? true : undefined,
              has_website:
                filterWebsite === "with_website"
                  ? true
                  : filterWebsite === "without_website"
                    ? false
                    : undefined,
              rating_min: filterMinRating > 0 ? filterMinRating : undefined,
              completeness_min:
                filterMinCompleteness > 0 ? filterMinCompleteness : undefined,
            }
          : undefined;
      const projectId =
        exportPreset === "project"
          ? exportProjectId
          : exportPreset === "filtered" && filterProjectId
            ? filterProjectId
            : undefined;

      const res = await downloadExport({
        format: exportFormat,
        preset: exportPreset,
        lead_ids: ids,
        project_id: projectId,
        filters,
        columns: cols,
      });
      setLastExportResult(res);
      const hist = await fetchExportHistory().catch(() => ({ items: [] }));
      setExportHistory(hist.items);
    } catch (err) {
      setExportError(
        err instanceof Error ? err.message : "Failed to generate export file"
      );
    } finally {
      setExporting(false);
    }
  };

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newProjectName.trim()) return;
    const created = await createProject({
      name: newProjectName.trim(),
      description: newProjectDesc.trim(),
    });
    setProjects((prev) => [created, ...prev]);
    setSelectedProjectId(created.id);
    setNewProjectName("");
    setNewProjectDesc("");
  };

  const handleSaveCurrentConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!savingConfigName.trim()) return;
    const created = await createSavedSearchConfig({
      name: savingConfigName.trim(),
      provider: selectedProvider,
      category_key: selectedCategory,
      keywords: customKeywords,
      field_tier: fieldTier,
      areas: areas.map(({ center, radius_m, label }) => ({
        type: "circle",
        center,
        radius_m,
        label,
      })),
    });
    setSavedConfigs((prev) => [created, ...prev]);
    setSavingConfigName("");
    setShowSaveConfigBar(false);
  };

  const updateActiveAreaCenter = (lat: number, lng: number) => {
    setAreas((prev) =>
      prev.map((a, idx) =>
        idx === activeAreaIndex ? { ...a, center: { lat, lng } } : a
      )
    );
  };

  const updateActiveAreaRadius = (radius_m: number) => {
    setAreas((prev) =>
      prev.map((a, idx) => (idx === activeAreaIndex ? { ...a, radius_m } : a))
    );
  };

  const addSearchArea = () => {
    if (areas.length >= 10) return;
    const preset = EGYPT_PRESETS[areas.length % EGYPT_PRESETS.length];
    const nextIdx = areas.length;
    setAreas((prev) => [
      ...prev,
      {
        id: `area-${Date.now()}`,
        type: "circle",
        center: { lat: preset.lat, lng: preset.lng },
        radius_m: preset.radius_m,
        label: preset.label,
      },
    ]);
    setActiveAreaIndex(nextIdx);
  };

  const removeSearchArea = (idx: number) => {
    if (areas.length <= 1) return;
    setAreas((prev) => prev.filter((_, i) => i !== idx));
    setActiveAreaIndex(0);
  };

  const loadSavedSearchConfig = (cfg: SavedSearchConfig) => {
    setSelectedProvider(cfg.provider);
    setSelectedCategory(cfg.category_key);
    setCustomKeywords(cfg.keywords);
    setFieldTier(cfg.field_tier);
    setAreas(
      cfg.areas.map((a, i) => ({
        id: `cfg-area-${i}`,
        type: "circle",
        center: a.center,
        radius_m: a.radius_m,
        label: a.label,
      }))
    );
    setActiveAreaIndex(0);
    setActiveSection("discover");
  };

  const currentProviderInfo = providers.find(
    (p) => p.key === selectedProvider
  );
  const plannedCells: PlannedCell[] = planResult?.cells || [];

  return (
    <AppShell
      activeSection={activeSection}
      onSelectSection={setActiveSection}
      mode={mode}
      leadsCount={leads.length}
      apiConnected={apiConnected}
      onRetryConnection={() => void loadWorkspaceData()}
    >
      {initialLoading && leads.length === 0 && (
        <div
          aria-busy="true"
          className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4"
        >
          {[0, 1, 2, 3].map((i) => (
            <div
              key={i}
              className="h-24 animate-pulse rounded-xl border border-zinc-800/80 bg-zinc-900/40 p-4"
            />
          ))}
        </div>
      )}

      {/* =================================================================
          SECTION 1: DASHBOARD
      ================================================================== */}
      {activeSection === "dashboard" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>Total Qualified Leads</span>
                <Building2 className="h-4 w-4 text-indigo-400" />
              </div>
              <div className="mt-2 text-2xl font-bold text-zinc-50 tabular-nums">
                {analytics?.total_leads ?? leads.length}
              </div>
              <div className="mt-1 text-[11px] text-emerald-400">
                {analytics?.new_leads ??
                  leads.filter((l) => l.status === "new").length}{" "}
                new / uncontacted
              </div>
            </div>

            <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>Verified Phone Numbers</span>
                <Phone className="h-4 w-4 text-emerald-400" />
              </div>
              <div className="mt-2 text-2xl font-bold text-zinc-50 tabular-nums">
                {analytics?.with_phone ??
                  leads.filter((l) => l.phone_e164).length}
              </div>
              <div className="mt-1 text-[11px] text-zinc-400">
                Normalized E.164 (+20 / Intl)
              </div>
            </div>

            <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>Leads with Websites</span>
                <Globe className="h-4 w-4 text-sky-400" />
              </div>
              <div className="mt-2 text-2xl font-bold text-sky-300 tabular-nums">
                {analytics?.with_website ??
                  leads.filter((l) => l.website_url).length}
              </div>
              <div className="mt-1 text-[11px] text-zinc-400">
                Eligible for contact enrichment
              </div>
            </div>

            <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>No-Website Opportunities</span>
                <Globe className="h-4 w-4 text-amber-400" />
              </div>
              <div className="mt-2 text-2xl font-bold text-amber-300 tabular-nums">
                {analytics?.without_website ??
                  leads.filter((l) => !l.website_url).length}
              </div>
              <div className="mt-1 text-[11px] text-zinc-400">
                High-conversion agency targets
              </div>
            </div>

            <div className="rounded-xl border border-zinc-800 bg-zinc-900/50 p-4">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>Avg Completeness & Rating</span>
                <Star className="h-4 w-4 text-amber-400" />
              </div>
              <div className="mt-2 text-2xl font-bold text-zinc-50 tabular-nums">
                {analytics?.average_completeness ?? 78}%{" "}
                <span className="text-sm font-normal text-zinc-400">
                  ({analytics?.average_rating ?? 4.5} ★)
                </span>
              </div>
              <div className="mt-1 text-[11px] text-indigo-300">
                {analytics?.with_email ?? 0} enriched emails discovered
              </div>
            </div>
          </div>

          {/* Dashboard Breakdowns: Category, Location, Projects & Recent Activity */}
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
              <div className="flex items-center justify-between">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Leads by Category & Location
                </h2>
                <button
                  type="button"
                  onClick={() => setActiveSection("analytics")}
                  className="text-[11px] text-indigo-400 hover:text-indigo-300"
                >
                  Full Analytics →
                </button>
              </div>
              <div className="mt-3 space-y-2 text-xs">
                {(analytics?.by_category || []).slice(0, 4).map((c) => (
                  <div
                    key={c.key}
                    className="flex items-center justify-between rounded-lg bg-zinc-950/70 px-2.5 py-1.5"
                  >
                    <span className="capitalize text-zinc-200">
                      {c.key.replace(/_/g, " ")}
                    </span>
                    <span className="font-mono text-zinc-300 tabular-nums">
                      {c.count}
                    </span>
                  </div>
                ))}
                <div className="pt-1 text-[11px] text-zinc-400">
                  Top cities:{" "}
                  {(analytics?.by_city || [])
                    .slice(0, 4)
                    .map((c) => `${c.city} (${c.count})`)
                    .join(" · ") || "—"}
                </div>
              </div>
            </div>

            <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
              <div className="flex items-center justify-between">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Active Search Projects
                </h2>
                <button
                  type="button"
                  onClick={() => setActiveSection("projects")}
                  className="text-[11px] text-indigo-400 hover:text-indigo-300"
                >
                  Manage Projects →
                </button>
              </div>
              <div className="mt-3 space-y-2 text-xs">
                {projects.slice(0, 3).map((proj) => (
                  <button
                    key={proj.id}
                    type="button"
                    onClick={() => {
                      setFilterProjectId(proj.id);
                      setActiveSection("leads");
                    }}
                    className="flex w-full items-center justify-between rounded-lg border border-zinc-800/80 bg-zinc-950/70 px-3 py-2 text-left hover:border-indigo-500/40"
                  >
                    <span className="flex items-center gap-2 truncate font-medium text-zinc-200">
                      <span
                        className="h-2.5 w-2.5 shrink-0 rounded-full"
                        style={{ backgroundColor: proj.color }}
                      />
                      <span className="truncate">{proj.name}</span>
                    </span>
                    <span className="shrink-0 font-mono text-[11px] text-zinc-400 tabular-nums">
                      {proj.leads_count} leads
                    </span>
                  </button>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
              <div className="flex items-center justify-between">
                <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Recent Search Activity
                </h2>
                <button
                  type="button"
                  onClick={() => setActiveSection(" exports".trim() as NavSection)}
                  className="text-[11px] text-indigo-400 hover:text-indigo-300"
                >
                  Export Data →
                </button>
              </div>
              <div className="mt-3 space-y-2 text-xs">
                {(analytics?.recent_jobs || []).slice(0, 3).map((job) => (
                  <div
                    key={job.id}
                    className="rounded-lg border border-zinc-800/80 bg-zinc-950/70 px-3 py-2"
                  >
                    <div className="flex items-center justify-between">
                      <span className="truncate font-medium text-zinc-200">
                        {job.query_summary}
                      </span>
                      <span className="font-mono text-[11px] text-emerald-400 tabular-nums">
                        +{job.places_new} new
                      </span>
                    </div>
                    <div className="mt-0.5 text-[11px] text-zinc-400 tabular-nums">
                      {job.cells_done} cells · {job.places_in_area} in radius ·{" "}
                      {job.duplicates_removed} deduped
                    </div>
                  </div>
                ))}
                {(analytics?.recent_jobs || []).length === 0 && (
                  <p className="text-zinc-500">
                    No search jobs recorded yet in this session.
                  </p>
                )}
              </div>
            </div>
          </div>

          {/* Saved Search Quick Launchers */}
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/30 p-5">
            <div className="flex items-center justify-between">
              <div>
                <h2 className="text-sm font-semibold text-zinc-100">
                  Saved Spatial Search Configurations
                </h2>
                <p className="text-xs text-zinc-400">
                  Launch a pre-configured multi-area search template in one click.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setActiveSection("discover")}
                className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-500"
              >
                Open Discovery Workbench →
              </button>
            </div>

            <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
              {savedConfigs.map((cfg) => (
                <div
                  key={cfg.id}
                  className="flex flex-col justify-between rounded-xl border border-zinc-800 bg-zinc-950 p-4"
                >
                  <div>
                    <div className="flex items-center justify-between text-[11px] text-indigo-400">
                      <span className="uppercase">{cfg.category_key}</span>
                      <span className="rounded bg-zinc-900 px-1.5 py-0.5 text-zinc-400">
                        {cfg.field_tier}
                      </span>
                    </div>
                    <div className="mt-1.5 text-sm font-semibold text-zinc-100">
                      {cfg.name}
                    </div>
                    <div className="mt-1 text-xs text-zinc-400">
                      Keywords: &ldquo;{cfg.keywords}&rdquo;
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => loadSavedSearchConfig(cfg)}
                    className="mt-4 inline-flex items-center justify-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 transition hover:border-indigo-500 hover:text-white"
                  >
                    <Compass className="h-3.5 w-3.5 text-indigo-400" />
                    Load & Plan Grid
                  </button>
                </div>
              ))}
            </div>
          </div>

          {/* Recent Leads Snapshot */}
          <LeadsDataTable
            leads={leads.slice(0, 15)}
            selectedIds={selectedLeadIds}
            onToggleSelect={toggleSelectLead}
            onToggleSelectAll={toggleSelectAllVisible}
            onInspectLead={setInspectedLead}
            onStatusChange={(id, status) =>
              void handleUpdateSingleLead(id, { status })
            }
            caption="Recent Qualified Business Leads"
          />
        </div>
      )}

      {/* =================================================================
          SECTION 2: DISCOVER LEADS (FLAGSHIP INTERFACE)
      ================================================================== */}
      {activeSection === "discover" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
            {/* Left 5 Columns: Search Configuration & Adaptive Quadtree Cost Estimator */}
            <div className="space-y-4 xl:col-span-5">
              <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4 space-y-4">
                <div className="flex items-center justify-between border-b border-zinc-800/80 pb-3">
                  <div>
                    <h2 className="text-sm font-semibold text-zinc-100">
                      Spatial Acquisition Configuration
                    </h2>
                    <p className="text-[11px] text-zinc-400">
                      Define category, geographic circles, and provider SKU tier.
                    </p>
                  </div>
                  <span className="rounded-md bg-indigo-500/15 px-2 py-0.5 font-mono text-[11px] text-indigo-300">
                    {areas.length} Area{areas.length > 1 ? "s" : ""}
                  </span>
                </div>

                {/* Provider & Target Project */}
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="block text-[11px] font-medium text-zinc-300">
                      Data Acquisition Provider
                    </label>
                    <select
                      value={selectedProvider}
                      onChange={(e) => setSelectedProvider(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-2 text-xs text-zinc-100 focus:border-indigo-500 focus:outline-none"
                    >
                      <option value="demo">
                        MapLead Demo Provider (Synthetic $0)
                      </option>
                      <option value="google_places">
                        Google Places API (New) — Official v1
                      </option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-[11px] font-medium text-zinc-300">
                      Destination Search Project
                    </label>
                    <select
                      value={selectedProjectId}
                      onChange={(e) => setSelectedProjectId(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-2 text-xs text-zinc-100 focus:border-indigo-500 focus:outline-none"
                    >
                      {projects.map((p) => (
                        <option key={p.id} value={p.id}>
                          {p.name}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* Category Selector & Custom Keywords */}
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="block text-[11px] font-medium text-zinc-300">
                      Business Category
                    </label>
                    <select
                      value={selectedCategory}
                      onChange={(e) => setSelectedCategory(e.target.value)}
                      className="mt-1 w-full rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-2 text-xs text-zinc-100 focus:border-indigo-500 focus:outline-none"
                    >
                      {categories.map((cat) => (
                        <option key={cat.key} value={cat.key}>
                          {cat.group} — {cat.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-[11px] font-medium text-zinc-300">
                      Custom Specialty / Keywords
                    </label>
                    <input
                      type="text"
                      value={customKeywords}
                      onChange={(e) => setCustomKeywords(e.target.value)}
                      placeholder="e.g. pediatric dentist, laser clinic..."
                      className="mt-1 w-full rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-2 text-xs text-zinc-100 focus:border-indigo-500 focus:outline-none"
                    />
                  </div>
                </div>

                {/* Field Tier Selector */}
                <div>
                  <label className="block text-[11px] font-medium text-zinc-300">
                    Provider Field Tier (Controls Requested Fields & Cost SKU)
                  </label>
                  <select
                    value={fieldTier}
                    onChange={(e) =>
                      setFieldTier(e.target.value as FieldTier)
                    }
                    className="mt-1 w-full rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-2 text-xs text-zinc-100 focus:border-indigo-500 focus:outline-none"
                  >
                    <option value="pro">
                      Pro ($32/1k) — Name, Address, Coordinates, Category, Status, Maps URL
                    </option>
                    <option value="enterprise">
                      Enterprise ($35/1k) — Adds Phone, Website, Rating, Reviews, Opening Hours
                    </option>
                    <option value="enterprise_atmosphere">
                      Enterprise + Atmosphere ($40/1k) — Adds Editorial Summary & Attributes
                    </option>
                  </select>
                </div>

                {/* Multi-Area Geographic Circles List */}
                <div className="space-y-2 rounded-lg border border-zinc-800/90 bg-zinc-950/70 p-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium text-zinc-200">
                      Geographic Search Areas ({areas.length}/10)
                    </span>
                    <button
                      type="button"
                      onClick={addSearchArea}
                      className="inline-flex items-center gap-1 rounded-md border border-zinc-700 bg-zinc-900 px-2 py-1 text-[11px] text-indigo-300 hover:border-indigo-500"
                    >
                      <Plus className="h-3 w-3" />
                      Add Search Area
                    </button>
                  </div>

                  <div className="flex flex-wrap gap-1.5">
                    {areas.map((area, idx) => (
                      <div
                        key={area.id}
                        className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-1 text-xs ${
                          idx === activeAreaIndex
                            ? "border-indigo-500 bg-indigo-500/15 text-indigo-200"
                            : "border-zinc-800 bg-zinc-900 text-zinc-400"
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => setActiveAreaIndex(idx)}
                          className="font-medium"
                        >
                          {area.label || `Area #${idx + 1}`} (
                          {(area.radius_m / 1000).toFixed(1)} km)
                        </button>
                        {areas.length > 1 && (
                          <button
                            type="button"
                            onClick={() => removeSearchArea(idx)}
                            aria-label={`Remove ${area.label}`}
                            className="text-zinc-500 hover:text-rose-400"
                          >
                            ×
                          </button>
                        )}
                      </div>
                    ))}
                  </div>

                  {/* Active Area Coordinates & Radius Controls */}
                  {areas[activeAreaIndex] && (
                    <div className="mt-2 space-y-2.5 pt-2 border-t border-zinc-800/70">
                      <div className="grid grid-cols-3 gap-2">
                        <div>
                          <label className="block text-[10px] text-zinc-400">
                            Area Label
                          </label>
                          <input
                            type="text"
                            value={areas[activeAreaIndex].label}
                            onChange={(e) => {
                              const val = e.target.value;
                              setAreas((prev) =>
                                prev.map((a, i) =>
                                  i === activeAreaIndex
                                    ? { ...a, label: val }
                                    : a
                                )
                              );
                            }}
                            className="mt-0.5 w-full rounded border border-zinc-800 bg-zinc-900 px-2 py-1 text-xs text-zinc-100"
                          />
                        </div>
                        <div>
                          <label className="block text-[10px] text-zinc-400">
                            Latitude
                          </label>
                          <input
                            type="number"
                            step="0.001"
                            value={areas[activeAreaIndex].center.lat}
                            onChange={(e) =>
                              updateActiveAreaCenter(
                                Number(e.target.value),
                                areas[activeAreaIndex].center.lng
                              )
                            }
                            className="mt-0.5 w-full rounded border border-zinc-800 bg-zinc-900 px-2 py-1 font-mono text-xs text-zinc-100 tabular-nums"
                          />
                        </div>
                        <div>
                          <label className="block text-[10px] text-zinc-400">
                            Longitude
                          </label>
                          <input
                            type="number"
                            step="0.001"
                            value={areas[activeAreaIndex].center.lng}
                            onChange={(e) =>
                              updateActiveAreaCenter(
                                areas[activeAreaIndex].center.lat,
                                Number(e.target.value)
                              )
                            }
                            className="mt-0.5 w-full rounded border border-zinc-800 bg-zinc-900 px-2 py-1 font-mono text-xs text-zinc-100 tabular-nums"
                          />
                        </div>
                      </div>

                      <div>
                        <div className="flex items-center justify-between text-xs">
                          <span className="text-zinc-400">
                            Search Radius:{" "}
                            <strong className="text-zinc-100 tabular-nums">
                              {(areas[activeAreaIndex].radius_m / 1000).toFixed(
                                1
                              )}{" "}
                              km
                            </strong>{" "}
                            ({areas[activeAreaIndex].radius_m.toLocaleString()}{" "}
                            m)
                          </span>
                          <span className="text-[11px] text-zinc-500">
                            Range: 0.5 km – 50 km
                          </span>
                        </div>
                        <input
                          type="range"
                          min={500}
                          max={50000}
                          step={500}
                          value={areas[activeAreaIndex].radius_m}
                          onChange={(e) =>
                            updateActiveAreaRadius(Number(e.target.value))
                          }
                          className="mt-1.5 w-full accent-indigo-500"
                        />
                      </div>
                    </div>
                  )}
                </div>

                {/* Pre-Flight Adaptive Quadtree Cost & Coverage Estimator */}
                {planResult && (
                  <div className="rounded-xl border border-indigo-500/30 bg-indigo-950/20 p-3.5 space-y-2.5 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-indigo-200">
                        Pre-Flight Quadtree Plan & Cost Estimate
                      </span>
                      <span className="rounded bg-indigo-500/20 px-2 py-0.5 font-mono text-[11px] text-indigo-300 tabular-nums">
                        {planResult.cells_count} cells ·{" "}
                        {planResult.initial_cell_m}m grid
                      </span>
                    </div>

                    <div className="grid grid-cols-3 gap-2 rounded-lg border border-zinc-800/80 bg-zinc-950/80 p-2.5 tabular-nums">
                      <div>
                        <div className="text-[10px] text-zinc-400">
                          Area Covered
                        </div>
                        <div className="font-semibold text-zinc-100">
                          {planResult.area_km2} km²
                        </div>
                      </div>
                      <div>
                        <div className="text-[10px] text-zinc-400">
                          Est. API Requests
                        </div>
                        <div className="font-semibold text-zinc-100">
                          {planResult.estimate.requests.expected}{" "}
                          <span className="text-[10px] font-normal text-zinc-400">
                            ({planResult.estimate.requests.min}–
                            {planResult.estimate.requests.max})
                          </span>
                        </div>
                      </div>
                      <div>
                        <div className="text-[10px] text-zinc-400">
                          Est. Gross Cost
                        </div>
                        <div className="font-semibold text-emerald-400">
                          ${planResult.estimate.cost_usd.expected.toFixed(2)}{" "}
                          <span className="text-[10px] font-normal text-zinc-400">
                            ({planResult.estimate.currency})
                          </span>
                        </div>
                      </div>
                    </div>

                    <ul className="space-y-1 text-[11px] text-zinc-400">
                      {planResult.coverage_notes.map((note, idx) => (
                        <li key={idx} className="flex items-start gap-1.5">
                          <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-400" />
                          <span>{note}</span>
                        </li>
                      ))}
                    </ul>

                    {planResult.warnings.length > 0 && (
                      <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-2 text-[11px] text-amber-200">
                        {planResult.warnings.map((w, i) => (
                          <div key={i} className="flex items-center gap-1.5">
                            <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-400" />
                            <span>{w}</span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {errorMessage && (
                  <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200">
                    {errorMessage}
                  </div>
                )}

                {/* Primary Run Discovery Button & Save Config */}
                <div className="flex flex-wrap items-center gap-2 pt-1">
                  <button
                    type="button"
                    disabled={executing || planning}
                    onClick={handleRunDiscovery}
                    className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white shadow-sm transition hover:bg-indigo-500 disabled:opacity-50"
                  >
                    {executing ? (
                      <>
                        <RefreshCw className="h-4 w-4 animate-spin" />
                        Acquiring & Normalizing Leads...
                      </>
                    ) : (
                      <>
                        <Play className="h-4 w-4 fill-current" />
                        Run Spatial Discovery Search
                      </>
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={() => setShowSaveConfigBar((s) => !s)}
                    className="rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2.5 text-xs font-medium text-zinc-200 hover:border-indigo-500"
                  >
                    Save Preset
                  </button>
                </div>

                {showSaveConfigBar && (
                  <form
                    onSubmit={handleSaveCurrentConfig}
                    className="flex items-center gap-2 rounded-lg border border-indigo-500/30 bg-indigo-950/20 p-2.5"
                  >
                    <input
                      type="text"
                      value={savingConfigName}
                      onChange={(e) => setSavingConfigName(e.target.value)}
                      placeholder="Preset name (e.g. All Cardiologists in Maadi 5km)..."
                      className="flex-1 rounded border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-100"
                    />
                    <button
                      type="submit"
                      className="rounded bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-500"
                    >
                      Save
                    </button>
                  </form>
                )}

                {/* Provider Data Policy Summary Box */}
                {currentProviderInfo && (
                  <div className="rounded-lg border border-zinc-800/80 bg-zinc-950/60 p-2.5 text-[11px] text-zinc-400">
                    <span className="font-medium text-zinc-300">
                      {currentProviderInfo.name} Policy ({currentProviderInfo.policy.attribution}):
                    </span>{" "}
                    {currentProviderInfo.policy.summary}
                  </div>
                )}
              </div>
            </div>

            {/* Right 7 Columns: Interactive Geographic Map + Live Job Telemetry */}
            <div className="space-y-4 xl:col-span-7">
              <GeographicSearchMap
                areas={areas}
                activeAreaIndex={activeAreaIndex}
                cells={plannedCells}
                leads={filteredLeads}
                selectedLeadId={inspectedLead?.id}
                onSelectLead={setInspectedLead}
                onUpdateCenter={updateActiveAreaCenter}
                heightClass="h-[470px]"
              />

              {/* Live Job Telemetry Banner (Truthful cell & deduplication counters) */}
              {lastJob && (
                <div className="rounded-xl border border-emerald-500/30 bg-emerald-950/15 p-4 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                      <span className="font-semibold text-emerald-200">
                        Discovery Job {lastJob.id} Completed (
                        {lastJob.query_summary})
                      </span>
                    </div>
                    <span className="font-mono text-[11px] text-zinc-300 tabular-nums">
                      Cells Executed: {lastJob.cells_done} /{" "}
                      {lastJob.cells_total} · Requests: {lastJob.requests_made}{" "}
                      · Actual Cost: ${lastJob.actual_cost_usd.toFixed(2)}
                    </span>
                  </div>
                  <div className="mt-2 grid grid-cols-2 gap-2 sm:grid-cols-4 tabular-nums">
                    <div className="rounded bg-zinc-900/80 p-2">
                      <div className="text-[10px] text-zinc-400">
                        Raw Provider Results
                      </div>
                      <div className="text-sm font-semibold text-zinc-100">
                        {lastJob.results_raw}
                      </div>
                    </div>
                    <div className="rounded bg-zinc-900/80 p-2">
                      <div className="text-[10px] text-zinc-400">
                        Inside Radius Boundary
                      </div>
                      <div className="text-sm font-semibold text-zinc-100">
                        {lastJob.places_in_area}
                      </div>
                    </div>
                    <div className="rounded bg-zinc-900/80 p-2">
                      <div className="text-[10px] text-zinc-400">
                        New Unique Leads Added
                      </div>
                      <div className="text-sm font-semibold text-emerald-400">
                        +{lastJob.places_new}
                      </div>
                    </div>
                    <div className="rounded bg-zinc-900/80 p-2">
                      <div className="text-[10px] text-zinc-400">
                        Duplicates Merged
                      </div>
                      <div className="text-sm font-semibold text-amber-300">
                        {lastJob.duplicates_removed}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* Results Filter Bar & Synchronized Leads Table */}
          <div className="space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-zinc-800 bg-zinc-900/40 p-3.5">
              <div className="flex flex-wrap items-center gap-2">
                <div className="relative">
                  <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-zinc-500" />
                  <input
                    type="search"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Filter results by name, street, district..."
                    className="w-60 rounded-lg border border-zinc-800 bg-zinc-950 pl-8 pr-3 py-1.5 text-xs text-zinc-100 focus:border-indigo-500 focus:outline-none"
                  />
                </div>

                <select
                  value={filterWebsite}
                  onChange={(e) =>
                    setFilterWebsite(
                      e.target.value as
                        | "all"
                        | "with_website"
                        | "without_website"
                    )
                  }
                  className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-200"
                >
                  <option value="all">Website: All Leads</option>
                  <option value="with_website">Has Website Only</option>
                  <option value="without_website">
                    Without Website (Digital Pitch)
                  </option>
                </select>

                <select
                  value={filterPhone}
                  onChange={(e) =>
                    setFilterPhone(e.target.value as "all" | "with_phone")
                  }
                  className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-200"
                >
                  <option value="all">Phone: All Leads</option>
                  <option value="with_phone">Has Verified Phone</option>
                </select>

                <select
                  value={filterMinRating}
                  onChange={(e) => setFilterMinRating(Number(e.target.value))}
                  className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-200"
                >
                  <option value={0}>Rating: Any</option>
                  <option value={4.0}>4.0+ Stars</option>
                  <option value={4.5}>4.5+ Stars</option>
                </select>
              </div>

              <div className="flex items-center gap-2 text-xs">
                <button
                  type="button"
                  onClick={handleRunEnrichment}
                  disabled={enriching}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-violet-500/40 bg-violet-500/15 px-3 py-1.5 font-medium text-violet-200 hover:bg-violet-500/25"
                >
                  <Sparkles className="h-3.5 w-3.5" />
                  {enriching ? "Enriching..." : "Enrich Websites & Emails"}
                </button>
                <button
                  type="button"
                  onClick={() => setActiveSection("exports")}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-800 px-3 py-1.5 font-medium text-zinc-100 hover:border-zinc-600"
                >
                  <Download className="h-3.5 w-3.5" />
                  Export ({filteredLeads.length})
                </button>
              </div>
            </div>

            <LeadsDataTable
              leads={filteredLeads}
              selectedIds={selectedLeadIds}
              onToggleSelect={toggleSelectLead}
              onToggleSelectAll={toggleSelectAllVisible}
              onInspectLead={setInspectedLead}
              onStatusChange={(id, status) =>
                void handleUpdateSingleLead(id, { status })
              }
            />
          </div>
        </div>
      )}

      {/* =================================================================
          SECTION 3: MY LEADS (CRM PIPELINE & BULK OPERATIONS)
      ================================================================== */}
      {activeSection === "leads" && (
        <div className="space-y-4">
          {/* Advanced Multi-Filter Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
            <div className="flex flex-wrap items-center gap-2">
              <Filter className="h-4 w-4 text-indigo-400" />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search leads..."
                className="w-52 rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-1.5 text-xs text-zinc-100"
              />

              <select
                value={filterProjectId}
                onChange={(e) => setFilterProjectId(e.target.value)}
                className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-200"
              >
                <option value="">All Search Projects</option>
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </select>

              <select
                value={filterCategory}
                onChange={(e) => setFilterCategory(e.target.value)}
                className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-200"
              >
                <option value="">All Categories</option>
                {categories.map((c) => (
                  <option key={c.key} value={c.key}>
                    {c.label}
                  </option>
                ))}
              </select>

              <select
                value={filterStatus}
                onChange={(e) => setFilterStatus(e.target.value)}
                className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-200"
              >
                <option value="">All CRM Statuses</option>
                <option value="new">New</option>
                <option value="not_contacted">Not Contacted</option>
                <option value="contacted">Contacted</option>
                <option value="interested">Interested</option>
                <option value="follow_up">Follow-up Required</option>
                <option value="converted">Converted</option>
                <option value="not_interested">Not Interested</option>
                <option value="invalid">Invalid</option>
              </select>

              <select
                value={filterWebsite}
                onChange={(e) =>
                  setFilterWebsite(
                    e.target.value as
                      | "all"
                      | "with_website"
                      | "without_website"
                  )
                }
                className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-200"
              >
                <option value="all">Website: Any</option>
                <option value="with_website">Has Website</option>
                <option value="without_website">No Website</option>
              </select>

              <select
                value={filterMinCompleteness}
                onChange={(e) =>
                  setFilterMinCompleteness(Number(e.target.value))
                }
                className="rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-200"
              >
                <option value={0}>Completeness: Any</option>
                <option value={60}>60%+ Completeness</option>
                <option value={80}>80%+ Completeness</option>
              </select>
            </div>

            {/* Saved Views Quick Buttons */}
            <div className="flex flex-wrap items-center gap-1.5 text-xs">
              <button
                type="button"
                onClick={() => {
                  setFilterWebsite("without_website");
                  setFilterPhone("with_phone");
                }}
                className="rounded-md border border-amber-500/30 bg-amber-500/10 px-2.5 py-1 text-amber-300 hover:bg-amber-500/20"
              >
                View: Call-Ready Without Website
              </button>
              <button
                type="button"
                onClick={() => {
                  setFilterCategory("");
                  setFilterStatus("");
                  setFilterProjectId("");
                  setFilterWebsite("all");
                  setFilterPhone("all");
                  setFilterMinRating(0);
                  setFilterMinCompleteness(0);
                  setSearchQuery("");
                }}
                className="rounded-md border border-zinc-800 bg-zinc-900 px-2.5 py-1 text-zinc-400 hover:text-zinc-200"
              >
                Reset Filters
              </button>
            </div>
          </div>

          {/* Bulk Action Bar */}
          {selectedLeadIds.size > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-indigo-500/40 bg-indigo-950/30 px-4 py-2.5 text-xs">
              <span className="font-semibold text-indigo-200">
                {selectedLeadIds.size} lead
                {selectedLeadIds.size > 1 ? "s" : ""} selected
              </span>
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={() =>
                    void handleBulkAction("update_status", "contacted")
                  }
                  className="rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-zinc-200 hover:border-indigo-500"
                >
                  Mark Contacted
                </button>
                <button
                  type="button"
                  onClick={() =>
                    void handleBulkAction("update_status", "interested")
                  }
                  className="rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-zinc-200 hover:border-indigo-500"
                >
                  Mark Interested
                </button>
                <button
                  type="button"
                  onClick={() =>
                    void handleBulkAction("add_tag", "priority-outreach")
                  }
                  className="rounded-md border border-zinc-700 bg-zinc-900 px-2.5 py-1 text-zinc-200 hover:border-indigo-500"
                >
                  + Tag &ldquo;priority-outreach&rdquo;
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setExportPreset("selected");
                    setActiveSection("exports");
                  }}
                  className="rounded-md bg-indigo-600 px-2.5 py-1 font-medium text-white hover:bg-indigo-500"
                >
                  Export Selected
                </button>
                <button
                  type="button"
                  onClick={() => void handleBulkAction("delete")}
                  className="inline-flex items-center gap-1 rounded-md border border-rose-500/40 bg-rose-500/15 px-2.5 py-1 text-rose-300 hover:bg-rose-500/25"
                >
                  <Trash2 className="h-3 w-3" />
                  Delete
                </button>
              </div>
            </div>
          )}

          <LeadsDataTable
            leads={filteredLeads}
            selectedIds={selectedLeadIds}
            onToggleSelect={toggleSelectLead}
            onToggleSelectAll={toggleSelectAllVisible}
            onInspectLead={setInspectedLead}
            onStatusChange={(id, status) =>
              void handleUpdateSingleLead(id, { status })
            }
          />
        </div>
      )}

      {/* =================================================================
          SECTION 4: SEARCH PROJECTS & SAVED CONFIGURATIONS
      ================================================================== */}
      {activeSection === "projects" && (
        <div className="space-y-6">
          {/* Create Project Form */}
          <form
            onSubmit={handleCreateProject}
            className="flex flex-wrap items-end gap-3 rounded-xl border border-zinc-800 bg-zinc-900/40 p-4"
          >
            <div className="min-w-[200px] flex-1">
              <label className="block text-[11px] font-medium text-zinc-300">
                New Project Name
              </label>
              <input
                type="text"
                value={newProjectName}
                onChange={(e) => setNewProjectName(e.target.value)}
                placeholder="e.g. New Cairo Specialty Clinics Q1"
                className="mt-1 w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-1.5 text-xs text-zinc-100"
              />
            </div>
            <div className="min-w-[240px] flex-[2]">
              <label className="block text-[11px] font-medium text-zinc-300">
                Campaign Description
              </label>
              <input
                type="text"
                value={newProjectDesc}
                onChange={(e) => setNewProjectDesc(e.target.value)}
                placeholder="Target vertical, outreach objective, or geographic territory..."
                className="mt-1 w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-1.5 text-xs text-zinc-100"
              />
            </div>
            <button
              type="submit"
              disabled={!newProjectName.trim()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-500 disabled:opacity-40"
            >
              <Plus className="h-3.5 w-3.5" />
              Create Project
            </button>
          </form>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            {projects.map((proj) => (
              <div
                key={proj.id}
                className="flex flex-col justify-between rounded-xl border border-zinc-800 bg-zinc-900/40 p-5"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span
                      className="h-3 w-3 rounded-full"
                      style={{ backgroundColor: proj.color }}
                    />
                    <span className="font-mono text-xs text-zinc-400 tabular-nums">
                      {proj.leads_count} Leads
                    </span>
                  </div>
                  <h3 className="mt-2 text-base font-semibold text-zinc-100">
                    {proj.name}
                  </h3>
                  <p className="mt-1 text-xs text-zinc-400">
                    {proj.description}
                  </p>
                </div>
                <div className="mt-4 flex items-center gap-2 pt-3 border-t border-zinc-800/70">
                  <button
                    type="button"
                    onClick={() => {
                      setSelectedProjectId(proj.id);
                      setActiveSection("discover");
                    }}
                    className="flex-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-500"
                  >
                    Add Searches to Project
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setFilterProjectId(proj.id);
                      setActiveSection("leads");
                    }}
                    className="rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-1.5 text-xs text-zinc-200 hover:border-zinc-600"
                  >
                    View Leads
                  </button>
                </div>
              </div>
            ))}
          </div>

          <div className="rounded-xl border border-zinc-800 bg-zinc-900/30 p-5">
            <h2 className="text-sm font-semibold text-zinc-100">
              Reusable Search Configurations
            </h2>
            <div className="mt-4 grid grid-cols-1 gap-3 md:grid-cols-3">
              {savedConfigs.map((cfg) => (
                <div
                  key={cfg.id}
                  className="rounded-xl border border-zinc-800 bg-zinc-950 p-4"
                >
                  <div className="text-sm font-semibold text-zinc-100">
                    {cfg.name}
                  </div>
                  <div className="mt-1 text-xs text-zinc-400">
                    Category: {cfg.category_key} · Tier: {cfg.field_tier}
                  </div>
                  <button
                    type="button"
                    onClick={() => loadSavedSearchConfig(cfg)}
                    className="mt-3 w-full rounded-lg border border-indigo-500/40 bg-indigo-500/15 px-3 py-1.5 text-xs font-medium text-indigo-300 hover:bg-indigo-500/25"
                  >
                    Load Configuration in Discover
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* =================================================================
          SECTION 5: MAPS EXPLORER
      ================================================================== */}
      {activeSection === "maps" && (
        <div className="space-y-4">
          <GeographicSearchMap
            areas={areas}
            activeAreaIndex={activeAreaIndex}
            cells={plannedCells}
            leads={filteredLeads}
            selectedLeadId={inspectedLead?.id}
            onSelectLead={setInspectedLead}
            onUpdateCenter={updateActiveAreaCenter}
            heightClass="h-[620px]"
          />
        </div>
      )}

      {/* =================================================================
          SECTION 6: MODULAR DATA ENRICHMENT ENGINE
      ================================================================== */}
      {activeSection === "enrichment" && (
        <div className="space-y-6">
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-5">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <h2 className="text-base font-semibold text-zinc-100">
                  Modular Post-Discovery Contact Enrichment Engine
                </h2>
                <p className="mt-1 max-w-2xl text-xs text-zinc-400">
                  Runs independently after initial discovery so you control processing time and cost.
                  Crawls official business websites to extract public email addresses, social media
                  profiles (Facebook, Instagram, LinkedIn), and domain metadata with per-field
                  provenance, timestamp, verification status, and confidence score. Never presents
                  guessed emails as verified contacts.
                </p>
              </div>
              <button
                type="button"
                onClick={handleRunEnrichment}
                disabled={enriching}
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-indigo-500 disabled:opacity-50"
              >
                <Sparkles className="h-4 w-4" />
                {enriching
                  ? "Running Website & Social Enrichment..."
                  : "Run Enrichment on Leads with Websites"}
              </button>
            </div>

            {enrichmentSummary && (
              <div className="mt-4 rounded-xl border border-emerald-500/30 bg-emerald-950/20 p-4 text-xs">
                <div className="font-semibold text-emerald-300">
                  Enrichment Job {enrichmentSummary.job_id} Finished
                </div>
                <div className="mt-2 grid grid-cols-3 gap-3 tabular-nums">
                  <div>
                    <span className="text-zinc-400">Websites Inspected:</span>{" "}
                    <strong className="text-zinc-100">
                      {enrichmentSummary.leads_processed}
                    </strong>
                  </div>
                  <div>
                    <span className="text-zinc-400">
                      Public Website Emails Found:
                    </span>{" "}
                    <strong className="text-emerald-400">
                      +{enrichmentSummary.emails_discovered}
                    </strong>
                  </div>
                  <div>
                    <span className="text-zinc-400">
                      Social Profiles Linked:
                    </span>{" "}
                    <strong className="text-sky-400">
                      +{enrichmentSummary.socials_discovered}
                    </strong>
                  </div>
                </div>
                {enrichmentSummary.notice && (
                  <p className="mt-2 text-[11px] text-amber-300">
                    {enrichmentSummary.notice}
                  </p>
                )}
              </div>
            )}
          </div>

          <LeadsDataTable
            leads={leads.filter((l) => l.website_url)}
            selectedIds={selectedLeadIds}
            onToggleSelect={toggleSelectLead}
            onToggleSelectAll={toggleSelectAllVisible}
            onInspectLead={setInspectedLead}
            caption="Leads Eligible for Website & Email Enrichment"
          />
        </div>
      )}

      {/* =================================================================
          SECTION 7: ANALYTICS & INTELLIGENCE
      ================================================================== */}
      {activeSection === "analytics" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
            {/* Leads by Category */}
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Leads by Business Category
              </h3>
              <div className="mt-3 space-y-2.5 text-xs">
                {(analytics?.by_category || []).map((item) => {
                  const pct = Math.min(
                    100,
                    Math.round(
                      (item.count / Math.max(1, analytics?.total_leads || 1)) *
                        100
                    )
                  );
                  return (
                    <div key={item.key}>
                      <div className="flex justify-between text-zinc-200">
                        <span className="capitalize">
                          {item.key.replace(/_/g, " ")}
                        </span>
                        <span className="font-mono tabular-nums">
                          {item.count} ({pct}%)
                        </span>
                      </div>
                      <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-zinc-800">
                        <div
                          className="h-full bg-indigo-500"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Leads by Geographic District */}
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Geographic Distribution
              </h3>
              <div className="mt-3 space-y-2.5 text-xs">
                {(analytics?.by_city || []).map((item) => {
                  const pct = Math.min(
                    100,
                    Math.round(
                      (item.count / Math.max(1, analytics?.total_leads || 1)) *
                        100
                    )
                  );
                  return (
                    <div key={item.city}>
                      <div className="flex justify-between text-zinc-200">
                        <span>{item.city}</span>
                        <span className="font-mono tabular-nums">
                          {item.count} ({pct}%)
                        </span>
                      </div>
                      <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-zinc-800">
                        <div
                          className="h-full bg-sky-500"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* CRM Lead Status Distribution */}
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                Lead Qualification Funnel
              </h3>
              <div className="mt-3 space-y-2.5 text-xs">
                {(analytics?.by_status || []).map((item) => {
                  const pct = Math.min(
                    100,
                    Math.round(
                      (item.count / Math.max(1, analytics?.total_leads || 1)) *
                        100
                    )
                  );
                  return (
                    <div key={item.status}>
                      <div className="flex justify-between text-zinc-200">
                        <span className="capitalize">
                          {item.status.replace(/_/g, " ")}
                        </span>
                        <span className="font-mono tabular-nums">
                          {item.count} ({pct}%)
                        </span>
                      </div>
                      <div className="mt-1 h-1.5 overflow-hidden rounded-full bg-zinc-800">
                        <div
                          className="h-full bg-emerald-500"
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* =================================================================
          SECTION 8: EXPORT SYSTEM
      ================================================================== */}
      {activeSection === "exports" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <div className="space-y-4 lg:col-span-5">
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-5 space-y-4">
              <div>
                <h2 className="text-base font-semibold text-zinc-100">
                  Policy-Compliant Lead Export Workbench
                </h2>
                <p className="mt-1 text-xs text-zinc-400">
                  Generate genuine Office Open XML Excel workbooks (<code className="text-indigo-300">.xlsx</code>),
                  UTF-8 BOM CSV spreadsheets (<code className="text-indigo-300">.csv</code>), or structured JSON packages
                  with preserved E.164 phone text, clickable website & Google Maps hyperlinks, frozen header rows, and
                  automatic Provider Data Policy filtering.
                </p>
              </div>

              <div>
                <label
                  htmlFor="export-format-select"
                  className="block text-xs font-medium text-zinc-300"
                >
                  Export Format
                </label>
                <select
                  id="export-format-select"
                  value={exportFormat}
                  onChange={(e) =>
                    setExportFormat(e.target.value as ExportFormat)
                  }
                  className="mt-1 w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-xs text-zinc-100"
                >
                  <option value="xlsx">
                    Excel Workbook (.xlsx — Genuine Office Open XML with Hyperlinks & Filters)
                  </option>
                  <option value="csv">
                    CSV Spreadsheet (.csv — UTF-8 with BOM for Excel & HubSpot)
                  </option>
                  <option value="json">
                    Structured JSON (.json — API & CRM Ingestion)
                  </option>
                </select>
              </div>

              <div>
                <label
                  htmlFor="export-preset-select"
                  className="block text-xs font-medium text-zinc-300"
                >
                  Lead Scope / Selection Preset
                </label>
                <select
                  id="export-preset-select"
                  value={exportPreset}
                  onChange={(e) =>
                    setExportPreset(e.target.value as ExportPreset)
                  }
                  className="mt-1 w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-xs text-zinc-100"
                >
                  <option value="all">
                    All Workspace Leads ({leads.length} records)
                  </option>
                  <option value="selected">
                    Selected Leads Only ({selectedLeadIds.size} records)
                  </option>
                  <option value="filtered">
                    Current Filtered View ({filteredLeads.length} records)
                  </option>
                  <option value="project">
                    Leads from a Specific Search Project
                  </option>
                  <option value="with_phone">
                    Only Leads with Verified Phone Numbers
                  </option>
                  <option value="with_website">
                    Only Leads with Websites
                  </option>
                  <option value="without_website">
                    Only Leads WITHOUT Websites (Agency Outreach Target List)
                  </option>
                </select>
              </div>

              {exportPreset === "project" && (
                <div>
                  <label
                    htmlFor="export-project-select"
                    className="block text-xs font-medium text-zinc-300"
                  >
                    Target Search Project
                  </label>
                  <select
                    id="export-project-select"
                    value={exportProjectId}
                    onChange={(e) => setExportProjectId(e.target.value)}
                    className="mt-1 w-full rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-2 text-xs text-zinc-100"
                  >
                    {projects.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.leads_count} leads)
                      </option>
                    ))}
                  </select>
                </div>
              )}

              {/* Custom Column Selection */}
              <div className="space-y-2 rounded-lg border border-zinc-800/80 bg-zinc-950/60 p-3">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-zinc-200">
                    Export Columns ({exportColumns.size}/{EXPORTABLE_COLUMNS.length})
                  </span>
                  <div className="flex items-center gap-2 text-[11px]">
                    <button
                      type="button"
                      onClick={() =>
                        setExportColumns(
                          new Set(EXPORTABLE_COLUMNS.map((c) => c.key))
                        )
                      }
                      className="text-indigo-400 hover:text-indigo-300"
                    >
                      Select All
                    </button>
                    <span className="text-zinc-600">·</span>
                    <button
                      type="button"
                      onClick={() =>
                        setExportColumns(
                          new Set(
                            EXPORTABLE_COLUMNS.filter((c) => c.defaultOn).map(
                              (c) => c.key
                            )
                          )
                        )
                      }
                      className="text-zinc-400 hover:text-zinc-200"
                    >
                      Reset Default
                    </button>
                  </div>
                </div>

                <div className="grid max-h-48 grid-cols-1 gap-1 overflow-y-auto pr-1 sm:grid-cols-2">
                  {EXPORTABLE_COLUMNS.map((col) => (
                    <label
                      key={col.key}
                      className="flex cursor-pointer items-center gap-2 rounded px-1.5 py-1 text-[11px] text-zinc-300 hover:bg-zinc-900"
                    >
                      <input
                        type="checkbox"
                        checked={exportColumns.has(col.key)}
                        onChange={() => toggleExportColumn(col.key)}
                        className="rounded border-zinc-700 bg-zinc-950 text-indigo-600"
                      />
                      <span className="truncate">{col.label}</span>
                    </label>
                  ))}
                </div>
              </div>

              {exportError && (
                <div
                  role="alert"
                  className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-200"
                >
                  {exportError}
                </div>
              )}

              <button
                type="button"
                disabled={exporting}
                onClick={() => void handleGenerateExport()}
                className="flex w-full items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-xs font-semibold text-white shadow-sm hover:bg-indigo-500 disabled:opacity-50"
              >
                <Download className="h-4 w-4" />
                {exporting
                  ? "Building Workbook..."
                  : `Generate & Download ${exportFormat.toUpperCase()} File`}
              </button>
            </div>
          </div>

          <div className="space-y-4 lg:col-span-7">
            <div className="rounded-xl border border-zinc-800 bg-zinc-900/30 p-5 space-y-4">
              <div>
                <h3 className="text-sm font-semibold text-zinc-100">
                  Provider Data Policy Compliance & Export Verification
                </h3>
                <p className="mt-1 text-xs text-zinc-400">
                  Every export runs through <code className="text-indigo-300">filter_exportable_fields()</code>.
                  Google Places content fields are automatically excluded from permanent file exports by
                  default (retaining Place ID + user-owned CRM notes/statuses/tags), whereas Demo,
                  Overture Maps, and First-Party Website Enrichment fields are exported in full.
                </p>
              </div>

              {lastExportResult && (
                <div className="rounded-lg border border-emerald-500/30 bg-emerald-950/20 p-3.5 text-xs text-emerald-200">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span>
                      Downloaded <strong>{lastExportResult.filename}</strong>
                    </span>
                    <span className="font-mono text-[11px] tabular-nums">
                      {lastExportResult.rowCount} rows ·{" "}
                      {(lastExportResult.sizeBytes / 1024).toFixed(1)} KB
                    </span>
                  </div>
                  {lastExportResult.excludedColumns.length > 0 && (
                    <div className="mt-1 text-[11px] text-amber-300">
                      Policy-restricted columns omitted:{" "}
                      {lastExportResult.excludedColumns.join(", ")}
                    </div>
                  )}
                </div>
              )}

              {/* Export History Table */}
              <div>
                <h4 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
                  Recent Export Jobs ({exportHistory.length})
                </h4>
                {exportHistory.length === 0 ? (
                  <p className="mt-2 text-xs text-zinc-500">
                    No exports generated in this session yet. Choose a format and click download to generate your first workbook.
                  </p>
                ) : (
                  <div className="mt-2 divide-y divide-zinc-800/80 rounded-lg border border-zinc-800 bg-zinc-950 text-xs">
                    {exportHistory.slice(0, 8).map((item) => (
                      <div
                        key={item.id}
                        className="flex flex-wrap items-center justify-between gap-2 px-3.5 py-2.5"
                      >
                        <div className="min-w-0">
                          <div className="truncate font-mono text-zinc-100">
                            {item.filename}
                          </div>
                          <div className="text-[11px] text-zinc-400">
                            Preset: <span className="text-zinc-300">{item.preset}</span> ·{" "}
                            {new Date(item.created_at).toLocaleTimeString()}
                          </div>
                        </div>
                        <div className="flex items-center gap-2 font-mono text-[11px] tabular-nums">
                          <span className="rounded bg-zinc-900 px-2 py-0.5 text-zinc-300">
                            {item.row_count} rows
                          </span>
                          {item.size_bytes !== undefined && (
                            <span className="text-zinc-400">
                              {(item.size_bytes / 1024).toFixed(1)} KB
                            </span>
                          )}
                          <span className="rounded bg-indigo-500/15 px-2 py-0.5 uppercase text-indigo-300">
                            {item.format}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}

      {/* =================================================================
          SECTION 9: TEAM COLLABORATION & 5-ROLE RBAC
      ================================================================== */}
      {activeSection === "team" && (
        <div className="space-y-6">
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-5">
            <h2 className="text-base font-semibold text-zinc-100">
              Workspace Team Members & Role-Based Access Control
            </h2>
            <p className="mt-1 text-xs text-zinc-400">
              Enforces the 5-tier RBAC hierarchy: Owner, Admin, Manager, Member, Viewer.
            </p>

            <div className="mt-4 divide-y divide-zinc-800 text-xs">
              {teamMembers.map((member) => (
                <div
                  key={member.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-3"
                >
                  <div>
                    <div className="font-semibold text-zinc-100">
                      {member.full_name}
                    </div>
                    <div className="text-zinc-400">{member.email}</div>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className="rounded-md border border-zinc-800 bg-zinc-900 px-2.5 py-1 font-mono text-[11px] text-zinc-300 tabular-nums">
                      {member.assigned_leads} assigned leads
                    </span>
                    <span className="rounded-md bg-indigo-500/15 px-2.5 py-1 text-[11px] font-semibold uppercase text-indigo-300">
                      {member.role}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* =================================================================
          SECTION 10: SETTINGS, CREDENTIALS & DATA RETENTION
      ================================================================== */}
      {activeSection === "settings" && (
        <div className="space-y-6">
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-5 space-y-4">
            <h2 className="text-base font-semibold text-zinc-100">
              Provider Credentials, API Key Separation & Security
            </h2>
            <p className="text-xs text-zinc-400">
              Server-side discovery keys are never shipped to the browser. Configure keys in{" "}
              <code className="text-indigo-300">.env</code> or via your cloud secret manager.
            </p>

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {providers.map((prov) => (
                <div
                  key={prov.key}
                  className="rounded-xl border border-zinc-800 bg-zinc-950 p-4 text-xs space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-zinc-100">
                      {prov.name}
                    </span>
                    <span
                      className={`rounded px-2 py-0.5 text-[10px] font-semibold uppercase ${
                        prov.configured
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-amber-500/15 text-amber-300"
                      }`}
                    >
                      {prov.configured ? "Configured" : "Key Not Set"}
                    </span>
                  </div>
                  <div className="text-zinc-400">{prov.status_message}</div>
                  <div className="rounded border border-zinc-800/80 bg-zinc-900/50 p-2 text-[11px] text-zinc-400">
                    <strong>Policy ({prov.policy.attribution}):</strong>{" "}
                    {prov.policy.summary}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Native <dialog> Lead Inspector Modal */}
      <LeadInspectorDialog
        lead={inspectedLead}
        open={inspectedLead !== null}
        onClose={() => setInspectedLead(null)}
        teamMembers={teamMembers}
        onUpdateLead={handleUpdateSingleLead}
        onAddNote={handleAddLeadNote}
      />
    </AppShell>
  );
}
