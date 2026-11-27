"use client";

import React, { useEffect, useId, useMemo, useState } from "react";
import {
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Columns,
  ExternalLink,
  Eye,
  Globe,
  Mail,
  MapPin,
  Phone,
  SearchX,
  Star,
} from "lucide-react";
import type { LeadRecord, LeadStatus } from "@/lib/types";

interface LeadsDataTableProps {
  leads: LeadRecord[];
  selectedIds: Set<string>;
  onToggleSelect: (id: string) => void;
  onToggleSelectAll: () => void;
  onInspectLead: (lead: LeadRecord) => void;
  onStatusChange?: (leadId: string, newStatus: LeadStatus) => void;
  caption?: string;
  defaultPageSize?: number;
  allowColumnToggle?: boolean;
  emptyActionLabel?: string;
  onEmptyAction?: () => void;
}

type SortKey =
  | "name"
  | "primary_category"
  | "city"
  | "rating"
  | "reviews_count"
  | "completeness_score"
  | "status";

type OptionalColumnKey =
  | "category"
  | "city"
  | "contacts"
  | "rating"
  | "completeness"
  | "status"
  | "assignee";

const OPTIONAL_COLUMNS: { key: OptionalColumnKey; label: string; defaultOn: boolean }[] = [
  { key: "category", label: "Category", defaultOn: true },
  { key: "city", label: "City / Governorate", defaultOn: true },
  { key: "contacts", label: "Contact Channels", defaultOn: true },
  { key: "rating", label: "Rating", defaultOn: true },
  { key: "completeness", label: "Completeness", defaultOn: true },
  { key: "status", label: "Lead Status", defaultOn: true },
  { key: "assignee", label: "Assigned Owner", defaultOn: false },
];

const STATUS_BADGE_STYLES: Record<LeadStatus, string> = {
  new: "bg-slate-500/15 text-slate-300 border-slate-500/30",
  not_contacted: "bg-zinc-500/15 text-zinc-300 border-zinc-500/30",
  contacted: "bg-sky-500/15 text-sky-300 border-sky-500/30",
  interested: "bg-violet-500/15 text-violet-300 border-violet-500/30",
  follow_up: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  converted: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
  not_interested: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  invalid: "bg-zinc-800 text-zinc-500 border-zinc-700 line-through",
};

const collator = new Intl.Collator(undefined, {
  numeric: true,
  sensitivity: "base",
});

/**
 * Accessible, high-density data table adhering to Modern Web Guidance
 * (`responsive-table` and `sortable-table`):
 * - Wrapped in a `tabIndex={0}` `role="region"` container linked to `<caption>` via `aria-labelledby`.
 * - Each sortable `<th scope="col">` wraps a `<button type="button">` and sets `aria-sort="ascending"`
 *   or `"descending"` only on the currently sorted column (omitted on all others).
 * - Text comparison uses `Intl.Collator` (`numeric: true, sensitivity: 'base'`).
 * - Single visually-hidden `role="status"` element announces sort changes without `aria-live` on `<table>`.
 */
export function LeadsDataTable({
  leads,
  selectedIds,
  onToggleSelect,
  onToggleSelectAll,
  onInspectLead,
  onStatusChange,
  caption = "Discovered Business Leads Directory",
  defaultPageSize = 25,
  allowColumnToggle = true,
  emptyActionLabel,
  onEmptyAction,
}: LeadsDataTableProps) {
  const captionId = useId();
  const [sortKey, setSortKey] = useState<SortKey>("completeness_score");
  const [sortDir, setSortDir] = useState<"ascending" | "descending">(
    "descending"
  );
  const [sortAnnouncement, setSortAnnouncement] = useState("");
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(defaultPageSize);
  const [showColumnMenu, setShowColumnMenu] = useState(false);
  const [visibleCols, setVisibleCols] = useState<Set<OptionalColumnKey>>(
    () =>
      new Set(
        OPTIONAL_COLUMNS.filter((c) => c.defaultOn).map((c) => c.key)
      )
  );

  // Reset to page 1 when leads list length changes (e.g., filter applied)
  useEffect(() => {
    setPage(1);
  }, [leads.length]);

  const toggleColumn = (col: OptionalColumnKey) => {
    setVisibleCols((prev) => {
      const next = new Set(prev);
      if (next.has(col)) next.delete(col);
      else next.add(col);
      return next;
    });
  };

  const handleSort = (key: SortKey, label: string) => {
    const nextDir: "ascending" | "descending" =
      sortKey === key
        ? sortDir === "ascending"
          ? "descending"
          : "ascending"
        : "ascending";
    setSortKey(key);
    setSortDir(nextDir);
    setSortAnnouncement(
      `Sorted by ${label}, ${nextDir}, ${leads.length} rows`
    );
  };

  const sortedLeads = useMemo(() => {
    const factor = sortDir === "ascending" ? 1 : -1;
    return [...leads].sort((a, b) => {
      if (
        sortKey === "rating" ||
        sortKey === "reviews_count" ||
        sortKey === "completeness_score"
      ) {
        const numA = Number(a[sortKey] ?? -1);
        const numB = Number(b[sortKey] ?? -1);
        return factor * (numA - numB);
      }
      const strA = String(a[sortKey] ?? "");
      const strB = String(b[sortKey] ?? "");
      return factor * collator.compare(strA, strB);
    });
  }, [leads, sortKey, sortDir]);

  const totalPages = Math.max(1, Math.ceil(sortedLeads.length / pageSize));
  const currentPage = Math.min(page, totalPages);
  const pagedLeads = useMemo(() => {
    const start = (currentPage - 1) * pageSize;
    return sortedLeads.slice(start, start + pageSize);
  }, [sortedLeads, currentPage, pageSize]);

  const allSelected =
    leads.length > 0 && leads.every((l) => selectedIds.has(l.id));

  if (leads.length === 0) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-zinc-800 bg-zinc-900/30 px-6 py-12 text-center">
        <div className="flex h-10 w-10 items-center justify-center rounded-full bg-zinc-800/80 text-zinc-400">
          <SearchX className="h-5 w-5" aria-hidden="true" />
        </div>
        <h3 className="mt-3 text-sm font-semibold text-zinc-100">
          No matching business leads
        </h3>
        <p className="mt-1 max-w-md text-xs text-zinc-400">
          No records match the current filters or search project. Adjust your filter criteria or run a spatial discovery search to acquire new leads.
        </p>
        {emptyActionLabel && onEmptyAction && (
          <button
            type="button"
            onClick={onEmptyAction}
            className="mt-4 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-medium text-white hover:bg-indigo-500"
          >
            {emptyActionLabel}
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="relative overflow-hidden rounded-xl border border-zinc-800 bg-zinc-950">
      <div role="status" className="sr-status">
        {sortAnnouncement}
      </div>

      {/* Table Toolbar: Record count & Column Visibility */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-zinc-800/80 bg-zinc-900/60 px-4 py-2 text-xs">
        <div className="flex items-center gap-2 text-zinc-400">
          <span className="font-medium text-zinc-200">{caption}</span>
          <span className="rounded bg-zinc-800 px-2 py-0.5 font-mono text-[11px] text-zinc-300 tabular-nums">
            {sortedLeads.length} total
          </span>
          {selectedIds.size > 0 && (
            <span className="rounded bg-indigo-500/20 px-2 py-0.5 font-mono text-[11px] text-indigo-300 tabular-nums">
              {selectedIds.size} selected
            </span>
          )}
        </div>

        <div className="relative flex items-center gap-2">
          {allowColumnToggle && (
            <div className="relative">
              <button
                type="button"
                aria-expanded={showColumnMenu}
                onClick={() => setShowColumnMenu((s) => !s)}
                className="inline-flex items-center gap-1.5 rounded-md border border-zinc-800 bg-zinc-900 px-2.5 py-1 text-[11px] font-medium text-zinc-300 hover:border-zinc-700 hover:text-white"
              >
                <Columns className="h-3.5 w-3.5 text-indigo-400" aria-hidden="true" />
                Columns ({visibleCols.size}/{OPTIONAL_COLUMNS.length})
              </button>
              {showColumnMenu && (
                <div className="absolute right-0 top-full z-20 mt-1.5 w-52 rounded-lg border border-zinc-800 bg-zinc-950 p-2 shadow-xl">
                  <div className="px-2 py-1 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                    Visible Table Columns
                  </div>
                  {OPTIONAL_COLUMNS.map((col) => (
                    <label
                      key={col.key}
                      className="flex cursor-pointer items-center gap-2 rounded px-2 py-1 text-xs text-zinc-200 hover:bg-zinc-900"
                    >
                      <input
                        type="checkbox"
                        checked={visibleCols.has(col.key)}
                        onChange={() => toggleColumn(col.key)}
                        className="rounded border-zinc-700 bg-zinc-950 text-indigo-600"
                      />
                      <span>{col.label}</span>
                    </label>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      <div
        tabIndex={0}
        role="region"
        aria-labelledby={captionId}
        className="table-region max-h-[600px]"
      >
        <table className="text-left text-xs">
          <caption id={captionId} className="sr-only">
            {caption} ({sortedLeads.length} records)
          </caption>
          <thead className="bg-zinc-900 text-[11px] font-semibold uppercase tracking-wider text-zinc-400">
            <tr>
              <th scope="col" className="w-10 border-b border-zinc-800 px-3 py-2.5">
                <input
                  type="checkbox"
                  checked={allSelected}
                  onChange={onToggleSelectAll}
                  aria-label="Select all visible leads"
                  className="rounded border-zinc-700 bg-zinc-950 text-indigo-600"
                />
              </th>

              <th
                scope="col"
                aria-sort={sortKey === "name" ? sortDir : undefined}
                className="border-b border-zinc-800"
              >
                <button
                  type="button"
                  onClick={() => handleSort("name", "Business Name")}
                >
                  <span>Business Name</span>
                  <ArrowUpDown className="h-3 w-3 opacity-60" aria-hidden="true" />
                </button>
              </th>

              {visibleCols.has("category") && (
                <th
                  scope="col"
                  aria-sort={sortKey === "primary_category" ? sortDir : undefined}
                  className="border-b border-zinc-800"
                >
                  <button
                    type="button"
                    onClick={() => handleSort("primary_category", "Category")}
                  >
                    <span>Category</span>
                    <ArrowUpDown className="h-3 w-3 opacity-60" aria-hidden="true" />
                  </button>
                </th>
              )}

              {visibleCols.has("city") && (
                <th
                  scope="col"
                  aria-sort={sortKey === "city" ? sortDir : undefined}
                  className="border-b border-zinc-800"
                >
                  <button
                    type="button"
                    onClick={() => handleSort("city", "Location")}
                  >
                    <span>City / Governorate</span>
                    <ArrowUpDown className="h-3 w-3 opacity-60" aria-hidden="true" />
                  </button>
                </th>
              )}

              {visibleCols.has("contacts") && (
                <th scope="col" className="border-b border-zinc-800 px-3 py-2.5">
                  Contact Channels
                </th>
              )}

              {visibleCols.has("rating") && (
                <th
                  scope="col"
                  aria-sort={sortKey === "rating" ? sortDir : undefined}
                  className="border-b border-zinc-800"
                >
                  <button
                    type="button"
                    onClick={() => handleSort("rating", "Rating")}
                  >
                    <span>Rating</span>
                    <ArrowUpDown className="h-3 w-3 opacity-60" aria-hidden="true" />
                  </button>
                </th>
              )}

              {visibleCols.has("completeness") && (
                <th
                  scope="col"
                  aria-sort={
                    sortKey === "completeness_score" ? sortDir : undefined
                  }
                  className="border-b border-zinc-800"
                >
                  <button
                    type="button"
                    onClick={() =>
                      handleSort("completeness_score", "Completeness")
                    }
                  >
                    <span>Completeness</span>
                    <ArrowUpDown className="h-3 w-3 opacity-60" aria-hidden="true" />
                  </button>
                </th>
              )}

              {visibleCols.has("status") && (
                <th
                  scope="col"
                  aria-sort={sortKey === "status" ? sortDir : undefined}
                  className="border-b border-zinc-800"
                >
                  <button
                    type="button"
                    onClick={() => handleSort("status", "Lead Status")}
                  >
                    <span>Lead Status</span>
                    <ArrowUpDown className="h-3 w-3 opacity-60" aria-hidden="true" />
                  </button>
                </th>
              )}

              {visibleCols.has("assignee") && (
                <th scope="col" className="border-b border-zinc-800 px-3 py-2.5">
                  Assigned To
                </th>
              )}

              <th scope="col" className="border-b border-zinc-800 px-3 py-2.5 text-right">
                Inspect
              </th>
            </tr>
          </thead>

          <tbody className="divide-y divide-zinc-800/60">
            {pagedLeads.map((lead) => {
              const isSelected = selectedIds.has(lead.id);
              return (
                <tr
                  key={lead.id}
                  className={`transition hover:bg-zinc-900/70 ${
                    isSelected ? "bg-indigo-950/25" : ""
                  }`}
                >
                  <td className="px-3 py-2.5">
                    <input
                      type="checkbox"
                      checked={isSelected}
                      onChange={() => onToggleSelect(lead.id)}
                      aria-label={`Select ${lead.name}`}
                      className="rounded border-zinc-700 bg-zinc-950 text-indigo-600"
                    />
                  </td>

                  <th
                    scope="row"
                    className="max-w-[240px] px-3 py-2.5 font-medium text-zinc-100"
                  >
                    <button
                      type="button"
                      onClick={() => onInspectLead(lead)}
                      className="truncate text-left font-medium text-zinc-100 hover:text-indigo-300"
                    >
                      {lead.name}
                    </button>
                    <div className="truncate text-[11px] font-normal text-zinc-500">
                      {lead.address_full || lead.external_id}
                    </div>
                  </th>

                  {visibleCols.has("category") && (
                    <td className="px-3 py-2.5">
                      <span className="rounded-md border border-zinc-800 bg-zinc-900 px-2 py-0.5 text-[11px] capitalize text-zinc-300">
                        {lead.primary_category.replace(/_/g, " ")}
                      </span>
                    </td>
                  )}

                  {visibleCols.has("city") && (
                    <td className="px-3 py-2.5 text-zinc-300">
                      <div className="flex items-center gap-1">
                        <MapPin className="h-3 w-3 text-zinc-500" aria-hidden="true" />
                        <span>{lead.city || "—"}</span>
                      </div>
                      <div className="text-[10px] text-zinc-500">
                        {lead.state || lead.country_code}
                      </div>
                    </td>
                  )}

                  {visibleCols.has("contacts") && (
                    <td className="px-3 py-2.5">
                      <div className="flex flex-wrap items-center gap-1.5">
                        {lead.phone_e164 ? (
                          <span
                            title={lead.phone_e164}
                            className="inline-flex items-center gap-1 rounded bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[11px] text-emerald-300 tabular-nums"
                          >
                            <Phone className="h-3 w-3" aria-hidden="true" />
                            {lead.phone_national || lead.phone_e164}
                          </span>
                        ) : (
                          <span className="text-[11px] text-zinc-500">
                            No phone
                          </span>
                        )}

                        {lead.website_url ? (
                          <a
                            href={lead.website_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 rounded bg-sky-500/10 px-1.5 py-0.5 text-[11px] text-sky-300 hover:bg-sky-500/20"
                          >
                            <Globe className="h-3 w-3" aria-hidden="true" />
                            Website
                            <ExternalLink className="h-2.5 w-2.5" aria-hidden="true" />
                          </a>
                        ) : (
                          <span className="rounded bg-amber-500/10 px-1.5 py-0.5 text-[10px] text-amber-300">
                            No Website
                          </span>
                        )}

                        {lead.primary_email && (
                          <span
                            title={lead.primary_email}
                            className="inline-flex items-center gap-1 rounded bg-violet-500/15 px-1.5 py-0.5 text-[11px] text-violet-300"
                          >
                            <Mail className="h-3 w-3" aria-hidden="true" />
                            {lead.primary_email}
                          </span>
                        )}
                      </div>
                    </td>
                  )}

                  {visibleCols.has("rating") && (
                    <td
                      className="px-3 py-2.5 tabular-nums"
                      data-value={lead.rating ?? -1}
                    >
                      {lead.rating !== null ? (
                        <div className="flex items-center gap-1 text-zinc-200">
                          <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" aria-hidden="true" />
                          <span className="font-semibold">{lead.rating}</span>
                          <span className="text-[11px] text-zinc-400">
                            ({lead.reviews_count ?? 0})
                          </span>
                        </div>
                      ) : (
                        <span className="text-zinc-500">—</span>
                      )}
                    </td>
                  )}

                  {visibleCols.has("completeness") && (
                    <td
                      className="px-3 py-2.5 tabular-nums"
                      data-value={lead.completeness_score}
                    >
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 w-14 overflow-hidden rounded-full bg-zinc-800">
                          <div
                            className={`h-full ${
                              lead.completeness_score >= 80
                                ? "bg-emerald-500"
                                : lead.completeness_score >= 60
                                  ? "bg-indigo-500"
                                  : "bg-amber-500"
                            }`}
                            style={{ width: `${lead.completeness_score}%` }}
                          />
                        </div>
                        <span className="font-mono text-[11px] text-zinc-300">
                          {lead.completeness_score}%
                        </span>
                      </div>
                    </td>
                  )}

                  {visibleCols.has("status") && (
                    <td className="px-3 py-2.5">
                      {onStatusChange ? (
                        <select
                          value={lead.status}
                          onChange={(e) =>
                            onStatusChange(lead.id, e.target.value as LeadStatus)
                          }
                          aria-label={`Change status for ${lead.name}`}
                          className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${
                            STATUS_BADGE_STYLES[lead.status] ||
                            STATUS_BADGE_STYLES.new
                          }`}
                        >
                          <option value="new">New</option>
                          <option value="not_contacted">Not Contacted</option>
                          <option value="contacted">Contacted</option>
                          <option value="interested">Interested</option>
                          <option value="follow_up">Follow-up</option>
                          <option value="converted">Converted</option>
                          <option value="not_interested">Not Interested</option>
                          <option value="invalid">Invalid</option>
                        </select>
                      ) : (
                        <span
                          className={`inline-flex rounded-md border px-2 py-0.5 text-[11px] font-medium ${
                            STATUS_BADGE_STYLES[lead.status] ||
                            STATUS_BADGE_STYLES.new
                          }`}
                        >
                          {lead.status.replace(/_/g, " ")}
                        </span>
                      )}
                    </td>
                  )}

                  {visibleCols.has("assignee") && (
                    <td className="px-3 py-2.5 text-zinc-300">
                      {lead.assignee_name || "Unassigned"}
                    </td>
                  )}

                  <td className="px-3 py-2.5 text-right">
                    <button
                      type="button"
                      onClick={() => onInspectLead(lead)}
                      className="inline-flex items-center gap-1 rounded-md border border-zinc-800 bg-zinc-900 px-2 py-1 text-[11px] text-zinc-300 transition hover:border-indigo-500/50 hover:text-white"
                    >
                      <Eye className="h-3 w-3" aria-hidden="true" />
                      Details
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>

      {/* Pagination Footer */}
      {sortedLeads.length > 10 && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-zinc-800/80 bg-zinc-900/50 px-4 py-2 text-xs text-zinc-400">
          <div className="flex items-center gap-2 tabular-nums">
            <span>
              Showing {(currentPage - 1) * pageSize + 1}–
              {Math.min(currentPage * pageSize, sortedLeads.length)} of{" "}
              {sortedLeads.length}
            </span>
            <select
              value={pageSize}
              onChange={(e) => {
                setPageSize(Number(e.target.value));
                setPage(1);
              }}
              aria-label="Rows per page"
              className="rounded border border-zinc-800 bg-zinc-950 px-2 py-0.5 text-[11px] text-zinc-300"
            >
              <option value={15}>15 / page</option>
              <option value={25}>25 / page</option>
              <option value={50}>50 / page</option>
              <option value={100}>100 / page</option>
            </select>
          </div>

          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={currentPage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="inline-flex items-center gap-1 rounded border border-zinc-800 bg-zinc-900 px-2 py-1 text-[11px] text-zinc-300 hover:border-zinc-700 disabled:opacity-40"
            >
              <ChevronLeft className="h-3 w-3" aria-hidden="true" />
              Prev
            </button>
            <span className="px-2 font-mono text-[11px] text-zinc-300 tabular-nums">
              Page {currentPage} of {totalPages}
            </span>
            <button
              type="button"
              disabled={currentPage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="inline-flex items-center gap-1 rounded border border-zinc-800 bg-zinc-900 px-2 py-1 text-[11px] text-zinc-300 hover:border-zinc-700 disabled:opacity-40"
            >
              Next
              <ChevronRight className="h-3 w-3" aria-hidden="true" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
