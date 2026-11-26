"use client";

import React, { useId, useMemo, useState } from "react";
import {
  ArrowUpDown,
  CheckCircle2,
  ExternalLink,
  Eye,
  Globe,
  Mail,
  MapPin,
  Phone,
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
}

type SortKey =
  | "name"
  | "primary_category"
  | "city"
  | "rating"
  | "reviews_count"
  | "completeness_score"
  | "status";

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
}: LeadsDataTableProps) {
  const captionId = useId();
  const [sortKey, setSortKey] = useState<SortKey>("completeness_score");
  const [sortDir, setSortDir] = useState<"ascending" | "descending">(
    "descending"
  );
  const [sortAnnouncement, setSortAnnouncement] = useState("");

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

  const allSelected =
    leads.length > 0 && leads.every((l) => selectedIds.has(l.id));

  return (
    <div className="relative overflow-hidden rounded-xl border border-zinc-800 bg-zinc-950">
      <div role="status" className="sr-status">
        {sortAnnouncement}
      </div>

      <div
        tabIndex={0}
        role="region"
        aria-labelledby={captionId}
        className="table-region max-h-[600px]"
      >
        <table className="text-left text-xs">
          <caption
            id={captionId}
            className="border-b border-zinc-800/80 bg-zinc-900/50 px-4 py-2 text-left text-[11px] font-medium text-zinc-400"
          >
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

              <th scope="col" className="border-b border-zinc-800 px-3 py-2.5">
                Contact Channels
              </th>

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

              <th scope="col" className="border-b border-zinc-800 px-3 py-2.5 text-right">
                Inspect
              </th>
            </tr>
          </thead>

          <tbody className="divide-y divide-zinc-800/60">
            {sortedLeads.map((lead) => {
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

                  <td className="px-3 py-2.5">
                    <span className="rounded-md border border-zinc-800 bg-zinc-900 px-2 py-0.5 text-[11px] capitalize text-zinc-300">
                      {lead.primary_category.replace(/_/g, " ")}
                    </span>
                  </td>

                  <td className="px-3 py-2.5 text-zinc-300">
                    <div className="flex items-center gap-1">
                      <MapPin className="h-3 w-3 text-zinc-500" />
                      <span>{lead.city || "—"}</span>
                    </div>
                    <div className="text-[10px] text-zinc-500">
                      {lead.state || lead.country_code}
                    </div>
                  </td>

                  <td className="px-3 py-2.5">
                    <div className="flex flex-wrap items-center gap-2">
                      {lead.phone_e164 ? (
                        <span
                          title={lead.phone_e164}
                          className="inline-flex items-center gap-1 rounded bg-emerald-500/10 px-1.5 py-0.5 font-mono text-[11px] text-emerald-300 tabular-nums"
                        >
                          <Phone className="h-3 w-3" />
                          {lead.phone_national || lead.phone_e164}
                        </span>
                      ) : (
                        <span className="text-[11px] text-zinc-600">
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
                          <Globe className="h-3 w-3" />
                          Website
                          <ExternalLink className="h-2.5 w-2.5" />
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
                          <Mail className="h-3 w-3" />
                          {lead.primary_email}
                        </span>
                      )}
                    </div>
                  </td>

                  <td
                    className="px-3 py-2.5 tabular-nums"
                    data-value={lead.rating ?? -1}
                  >
                    {lead.rating !== null ? (
                      <div className="flex items-center gap-1 text-zinc-200">
                        <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                        <span className="font-semibold">{lead.rating}</span>
                        <span className="text-[11px] text-zinc-500">
                          ({lead.reviews_count ?? 0})
                        </span>
                      </div>
                    ) : (
                      <span className="text-zinc-600">—</span>
                    )}
                  </td>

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

                  <td className="px-3 py-2.5 text-right">
                    <button
                      type="button"
                      onClick={() => onInspectLead(lead)}
                      className="inline-flex items-center gap-1 rounded-md border border-zinc-800 bg-zinc-900 px-2 py-1 text-[11px] text-zinc-300 transition hover:border-indigo-500/50 hover:text-white"
                    >
                      <Eye className="h-3 w-3" />
                      Details
                    </button>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
