"use client";

import React, { useState } from "react";
import {
  CheckCircle2,
  Clock,
  ExternalLink,
  Globe,
  HelpCircle,
  Lock,
  Mail,
  MapPin,
  MessageSquarePlus,
  Phone,
  ShieldCheck,
  Star,
  XCircle,
} from "lucide-react";
import { ModalDialog } from "@/components/ui/ModalDialog";
import type {
  FieldProvenance,
  LeadPriority,
  LeadRecord,
  LeadStatus,
  TeamMember,
} from "@/lib/types";

interface LeadInspectorDialogProps {
  lead: LeadRecord | null;
  open: boolean;
  onClose: () => void;
  teamMembers: TeamMember[];
  onUpdateLead: (
    leadId: string,
    patch: Partial<Pick<LeadRecord, "status" | "priority" | "assignee_id" | "tags">>
  ) => Promise<void>;
  onAddNote: (leadId: string, body: string) => Promise<void>;
}

const STATUS_OPTIONS: { value: LeadStatus; label: string }[] = [
  { value: "new", label: "New" },
  { value: "not_contacted", label: "Not Contacted" },
  { value: "contacted", label: "Contacted" },
  { value: "interested", label: "Interested" },
  { value: "follow_up", label: "Follow-up Required" },
  { value: "converted", label: "Converted" },
  { value: "not_interested", label: "Not Interested" },
  { value: "invalid", label: "Invalid" },
];

const PRIORITY_OPTIONS: { value: LeadPriority; label: string }[] = [
  { value: "low", label: "Low" },
  { value: "medium", label: "Medium" },
  { value: "high", label: "High" },
  { value: "urgent", label: "Urgent" },
];

function ProvenanceBadge({ prov }: { prov?: FieldProvenance }) {
  if (!prov) {
    return (
      <span className="inline-flex items-center gap-1 rounded bg-zinc-800 px-1.5 py-0.5 text-[10px] text-zinc-400">
        <HelpCircle className="h-3 w-3" />
        not_investigated
      </span>
    );
  }
  switch (prov.state) {
    case "available":
      return (
        <span className="inline-flex items-center gap-1 rounded bg-emerald-500/15 px-1.5 py-0.5 text-[10px] font-medium text-emerald-300">
          <CheckCircle2 className="h-3 w-3" />
          available ({prov.source || "provider"})
        </span>
      );
    case "unavailable":
      return (
        <span className="inline-flex items-center gap-1 rounded bg-zinc-800 px-1.5 py-0.5 text-[10px] text-zinc-400">
          <XCircle className="h-3 w-3 text-zinc-500" />
          unavailable (checked)
        </span>
      );
    case "not_investigated":
      return (
        <span className="inline-flex items-center gap-1 rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] text-amber-300">
          <HelpCircle className="h-3 w-3" />
          not_investigated
        </span>
      );
    case "restricted":
      return (
        <span className="inline-flex items-center gap-1 rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] text-rose-300">
          <Lock className="h-3 w-3" />
          restricted (policy TTL expired)
        </span>
      );
    default:
      return (
        <span className="inline-flex items-center gap-1 rounded bg-rose-500/15 px-1.5 py-0.5 text-[10px] text-rose-300">
          error
        </span>
      );
  }
}

export function LeadInspectorDialog({
  lead,
  open,
  onClose,
  teamMembers,
  onUpdateLead,
  onAddNote,
}: LeadInspectorDialogProps) {
  const [noteText, setNoteText] = useState("");
  const [savingNote, setSavingNote] = useState(false);

  if (!lead) return null;

  const handleNoteSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!noteText.trim()) return;
    setSavingNote(true);
    try {
      await onAddNote(lead.id, noteText.trim());
      setNoteText("");
    } finally {
      setSavingNote(false);
    }
  };

  return (
    <ModalDialog
      open={open}
      onClose={onClose}
      title={lead.name}
      subtitle={`${lead.primary_category.toUpperCase()} · Place ID: ${lead.external_id} · Source: ${lead.attribution}`}
      maxWidthClass="max-w-4xl"
    >
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Left 2 Columns: Business Intelligence & Field Provenance */}
        <div className="space-y-5 lg:col-span-2">
          {/* Top Metrics Strip */}
          <div className="grid grid-cols-3 gap-3 rounded-xl border border-zinc-800/80 bg-zinc-900/50 p-3.5">
            <div>
              <div className="text-[11px] text-zinc-400">Data Completeness</div>
              <div className="mt-1 flex items-center gap-2">
                <span className="text-lg font-semibold text-zinc-100 tabular-nums">
                  {lead.completeness_score}%
                </span>
                <div className="h-2 flex-1 overflow-hidden rounded-full bg-zinc-800">
                  <div
                    className="h-full bg-indigo-500"
                    style={{ width: `${lead.completeness_score}%` }}
                  />
                </div>
              </div>
            </div>
            <div>
              <div className="text-[11px] text-zinc-400">Reputation</div>
              <div className="mt-1 flex items-center gap-1.5 text-sm font-semibold text-zinc-100 tabular-nums">
                <Star className="h-4 w-4 fill-amber-400 text-amber-400" />
                {lead.rating ?? "—"}
                <span className="text-xs font-normal text-zinc-400">
                  ({lead.reviews_count ?? 0} reviews)
                </span>
              </div>
            </div>
            <div>
              <div className="text-[11px] text-zinc-400">Verification</div>
              <div className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-emerald-400">
                <ShieldCheck className="h-4 w-4" />
                {lead.verification_status}
              </div>
            </div>
          </div>

          {/* Field-by-Field Provenance Matrix (distinguishing unavailable vs not_investigated) */}
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/30 p-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Normalized Business Intelligence & Field Provenance
            </h2>
            <p className="mt-0.5 text-[11px] text-zinc-500">
              Distinguishes verified provider values from fields that are unavailable vs. not yet investigated.
            </p>

            <div className="mt-3 divide-y divide-zinc-800/70 text-xs">
              <div className="flex items-center justify-between py-2">
                <span className="flex items-center gap-2 text-zinc-400">
                  <MapPin className="h-3.5 w-3.5 text-indigo-400" />
                  Address
                </span>
                <div className="flex items-center gap-3 text-right">
                  <span className="max-w-xs truncate text-zinc-200">
                    {lead.address_full || "—"}
                  </span>
                  <ProvenanceBadge prov={lead.field_status.address_full} />
                </div>
              </div>

              <div className="flex items-center justify-between py-2">
                <span className="flex items-center gap-2 text-zinc-400">
                  <Phone className="h-3.5 w-3.5 text-emerald-400" />
                  Phone (E.164 / National)
                </span>
                <div className="flex items-center gap-3">
                  <span className="font-mono text-zinc-200 tabular-nums">
                    {lead.phone_e164
                      ? `${lead.phone_e164} (${lead.phone_national || ""})`
                      : "Not Listed"}
                  </span>
                  <ProvenanceBadge prov={lead.field_status.phone} />
                </div>
              </div>

              <div className="flex items-center justify-between py-2">
                <span className="flex items-center gap-2 text-zinc-400">
                  <Globe className="h-3.5 w-3.5 text-sky-400" />
                  Website URL
                </span>
                <div className="flex items-center gap-3">
                  {lead.website_url ? (
                    <a
                      href={lead.website_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-sky-400 underline hover:text-sky-300"
                    >
                      {lead.website_domain || lead.website_url}
                      <ExternalLink className="h-3 w-3" />
                    </a>
                  ) : (
                    <span className="text-amber-300/90">
                      No website listed
                    </span>
                  )}
                  <ProvenanceBadge prov={lead.field_status.website} />
                </div>
              </div>

              <div className="flex items-center justify-between py-2">
                <span className="flex items-center gap-2 text-zinc-400">
                  <Mail className="h-3.5 w-3.5 text-violet-400" />
                  Enriched Email
                </span>
                <div className="flex items-center gap-3">
                  <span className="font-mono text-zinc-200">
                    {lead.primary_email || "Run enrichment to investigate"}
                  </span>
                  <ProvenanceBadge prov={lead.field_status.email} />
                </div>
              </div>

              <div className="flex items-center justify-between py-2">
                <span className="flex items-center gap-2 text-zinc-400">
                  <Clock className="h-3.5 w-3.5 text-amber-400" />
                  Social Profiles
                </span>
                <div className="flex items-center gap-3">
                  <span className="text-zinc-300">
                    {Object.keys(lead.social_links || {}).length > 0
                      ? Object.keys(lead.social_links).join(", ")
                      : "None discovered yet"}
                  </span>
                  <ProvenanceBadge prov={lead.field_status.social_links} />
                </div>
              </div>
            </div>
          </div>

          {/* Notes Composer & Notes List */}
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/30 p-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Qualification Notes & Call Logs
            </h2>
            <form onSubmit={handleNoteSubmit} className="mt-2.5 flex gap-2">
              <input
                type="text"
                value={noteText}
                onChange={(e) => setNoteText(e.target.value)}
                placeholder="Add qualification note, receptionist contact, or follow-up summary..."
                className="flex-1 rounded-lg border border-zinc-800 bg-zinc-950 px-3 py-1.5 text-xs text-zinc-100 focus:border-indigo-500 focus:outline-none"
              />
              <button
                type="submit"
                disabled={savingNote || !noteText.trim()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white transition hover:bg-indigo-500 disabled:opacity-50"
              >
                <MessageSquarePlus className="h-3.5 w-3.5" />
                Add Note
              </button>
            </form>

            <div className="mt-3 space-y-2">
              {lead.notes.map((n) => (
                <div
                  key={n.id}
                  className="rounded-lg border border-zinc-800/80 bg-zinc-950/70 p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between text-[11px] text-zinc-400">
                    <span className="font-medium text-zinc-300">
                      {n.author_name}
                    </span>
                    <span>{new Date(n.created_at).toLocaleString()}</span>
                  </div>
                  <p className="mt-1 text-zinc-200">{n.body}</p>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Right Column: CRM Pipeline Controls & Activity Timeline */}
        <div className="space-y-4">
          <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-4 space-y-3">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              CRM Lead Ownership
            </h2>

            <div>
              <label className="block text-[11px] text-zinc-400">
                Pipeline Status
              </label>
              <select
                value={lead.status}
                onChange={(e) =>
                  onUpdateLead(lead.id, {
                    status: e.target.value as LeadStatus,
                  })
                }
                className="mt-1 w-full rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-100"
              >
                {STATUS_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] text-zinc-400">Priority</label>
              <select
                value={lead.priority}
                onChange={(e) =>
                  onUpdateLead(lead.id, {
                    priority: e.target.value as LeadPriority,
                  })
                }
                className="mt-1 w-full rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-100"
              >
                {PRIORITY_OPTIONS.map((opt) => (
                  <option key={opt.value} value={opt.value}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-[11px] text-zinc-400">
                Assigned Team Member
              </label>
              <select
                value={lead.assignee_id || ""}
                onChange={(e) =>
                  onUpdateLead(lead.id, { assignee_id: e.target.value })
                }
                className="mt-1 w-full rounded-lg border border-zinc-800 bg-zinc-950 px-2.5 py-1.5 text-xs text-zinc-100"
              >
                {teamMembers.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.full_name} ({m.role})
                  </option>
                ))}
              </select>
            </div>

            {lead.google_maps_url && (
              <a
                href={lead.google_maps_url}
                target="_blank"
                rel="noreferrer"
                className="mt-2 flex w-full items-center justify-center gap-1.5 rounded-lg border border-zinc-700 bg-zinc-800/80 px-3 py-2 text-xs font-medium text-zinc-100 transition hover:border-indigo-500/50"
              >
                Open in Google Maps
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
            )}
          </div>

          <div className="rounded-xl border border-zinc-800 bg-zinc-900/30 p-4">
            <h2 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Activity History
            </h2>
            <div className="mt-3 space-y-2.5 text-xs">
              {lead.activities.map((act) => (
                <div
                  key={act.id}
                  className="border-l-2 border-indigo-500/50 pl-2.5"
                >
                  <div className="text-zinc-200">{act.summary}</div>
                  <div className="text-[10px] text-zinc-500">
                    {act.actor_name} ·{" "}
                    {new Date(act.occurred_at).toLocaleTimeString()}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </ModalDialog>
  );
}
