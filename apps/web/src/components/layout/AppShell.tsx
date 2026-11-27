"use client";

import React from "react";
import {
  BarChart3,
  Building2,
  Compass,
  Download,
  FolderKanban,
  LayoutDashboard,
  Map,
  Settings,
  ShieldAlert,
  Sparkles,
  Users,
  WifiOff,
} from "lucide-react";

export type NavSection =
  | "dashboard"
  | "discover"
  | "leads"
  | "projects"
  | "maps"
  | "enrichment"
  | "analytics"
  | "exports"
  | "team"
  | "settings";

export interface NavItemSpec {
  key: NavSection;
  label: string;
  description: string;
  group: "Acquisition" | "Intelligence & CRM" | "Workspace";
  badge?: string;
  icon: React.ComponentType<{ className?: string }>;
}

export const NAV_ITEMS: NavItemSpec[] = [
  {
    key: "dashboard",
    label: "Overview",
    description: "Real-time workspace metrics, quality benchmarks, and recent discovery activity.",
    group: "Acquisition",
    icon: LayoutDashboard,
  },
  {
    key: "discover",
    label: "Discover Leads",
    description: "Adaptive quadtree spatial planning, radius targeting, and multi-area lead acquisition.",
    group: "Acquisition",
    badge: "Quadtree",
    icon: Compass,
  },
  {
    key: "leads",
    label: "Lead Database",
    description: "Filter, sort, assign, qualify, and manage discovered businesses across your CRM pipeline.",
    group: "Intelligence & CRM",
    icon: Building2,
  },
  {
    key: "projects",
    label: "Search Projects",
    description: "Organize campaigns by territory or vertical and reuse saved search templates.",
    group: "Acquisition",
    icon: FolderKanban,
  },
  {
    key: "maps",
    label: "Interactive Maps",
    description: "Full-screen geospatial canvas displaying search boundaries, quadtree cells, and lead pins.",
    group: "Acquisition",
    icon: Map,
  },
  {
    key: "enrichment",
    label: "Enrichment",
    description: "Post-discovery contact enrichment for public website emails, socials, and domain signals.",
    group: "Intelligence & CRM",
    icon: Sparkles,
  },
  {
    key: "analytics",
    label: "Analytics",
    description: "Category distribution, geographic concentration, completeness scores, and pipeline funnel.",
    group: "Intelligence & CRM",
    icon: BarChart3,
  },
  {
    key: "exports",
    label: "Exports",
    description: "Download policy-compliant Excel (.xlsx), CSV, and JSON lead packages with custom columns.",
    group: "Intelligence & CRM",
    icon: Download,
  },
  {
    key: "team",
    label: "Team Management",
    description: "Workspace members, lead assignment distribution, and 5-tier role-based access control.",
    group: "Workspace",
    icon: Users,
  },
  {
    key: "settings",
    label: "Settings",
    description: "Provider credentials, server/browser API key separation, and data retention policies.",
    group: "Workspace",
    icon: Settings,
  },
];

const NAV_GROUPS: NavItemSpec["group"][] = [
  "Acquisition",
  "Intelligence & CRM",
  "Workspace",
];

interface AppShellProps {
  activeSection: NavSection;
  onSelectSection: (section: NavSection) => void;
  mode: "demo" | "live";
  leadsCount: number;
  apiConnected: boolean;
  onRetryConnection?: () => void;
  children: React.ReactNode;
}

export function AppShell({
  activeSection,
  onSelectSection,
  mode,
  leadsCount,
  apiConnected,
  onRetryConnection,
  children,
}: AppShellProps) {
  const activeItem =
    NAV_ITEMS.find((n) => n.key === activeSection) ?? NAV_ITEMS[0];

  return (
    <div className="flex min-h-screen flex-col bg-zinc-950 text-zinc-100">
      {/* Persistent Mode & Policy Transparency Banner */}
      {mode === "demo" && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-amber-500/20 bg-amber-500/10 px-4 py-1.5 text-xs text-amber-200">
          <div className="flex items-center gap-2">
            <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-amber-400" aria-hidden="true" />
            <span>
              <strong>DEMO MODE:</strong> Synthetic businesses are prefixed with{" "}
              <code className="rounded bg-amber-950/70 px-1 py-0.5 text-[11px]">
                [DEMO]
              </code>{" "}
              and make zero external paid requests. Switch to{" "}
              <code className="rounded bg-amber-950/70 px-1 py-0.5 text-[11px]">
                Google Places API (New)
              </code>{" "}
              in Discover to preview live SKU cost estimates.
            </span>
          </div>
          <button
            type="button"
            onClick={() => onSelectSection("settings")}
            className="font-medium text-amber-300 underline hover:text-white"
          >
            Configure Live API Keys →
          </button>
        </div>
      )}

      {!apiConnected && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-2 border-b border-rose-500/30 bg-rose-950/40 px-4 py-2 text-xs text-rose-200"
        >
          <div className="flex items-center gap-2">
            <WifiOff className="h-3.5 w-3.5 shrink-0 text-rose-400" aria-hidden="true" />
            <span>
              <strong>Backend API unreachable.</strong> Verify the FastAPI server is running and reachable via{" "}
              <code className="rounded bg-rose-950 px-1 py-0.5">/api/v1/health</code>.
            </span>
          </div>
          {onRetryConnection && (
            <button
              type="button"
              onClick={onRetryConnection}
              className="rounded-md border border-rose-400/40 bg-rose-500/20 px-2.5 py-1 font-medium text-rose-100 hover:bg-rose-500/30"
            >
              Retry Connection
            </button>
          )}
        </div>
      )}

      <div className="flex flex-1">
        {/* Desktop & Tablet Sidebar Navigation */}
        <aside className="hidden w-64 shrink-0 flex-col border-r border-zinc-800/80 bg-zinc-950 md:flex">
          <div className="flex items-center justify-between border-b border-zinc-800/80 px-4 py-3.5">
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-600 font-bold text-white shadow-sm">
                M
              </div>
              <div>
                <div className="flex items-center gap-1.5 text-sm font-semibold tracking-tight text-white">
                  MapLead
                  <span className="rounded bg-indigo-500/20 px-1.5 py-0.5 text-[10px] font-medium text-indigo-300">
                    v1.0
                  </span>
                </div>
                <div className="text-[11px] text-zinc-400">
                  Lead Intelligence Platform
                </div>
              </div>
            </div>
          </div>

          <nav
            aria-label="Primary Navigation"
            className="flex-1 space-y-4 overflow-y-auto px-2.5 py-3"
          >
            {NAV_GROUPS.map((group) => {
              const groupItems = NAV_ITEMS.filter((i) => i.group === group);
              return (
                <div key={group}>
                  <div className="px-3 pb-1 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
                    {group}
                  </div>
                  <div className="space-y-0.5">
                    {groupItems.map((item) => {
                      const Icon = item.icon;
                      const isActive = activeSection === item.key;
                      return (
                        <button
                          key={item.key}
                          type="button"
                          aria-current={isActive ? "page" : undefined}
                          onClick={() => onSelectSection(item.key)}
                          className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-xs font-medium transition ${
                            isActive
                              ? "bg-indigo-600/15 text-indigo-200 ring-1 ring-indigo-500/35"
                              : "text-zinc-400 hover:bg-zinc-900 hover:text-zinc-100"
                          }`}
                        >
                          <span className="flex items-center gap-2.5">
                            <Icon
                              className={`h-4 w-4 ${
                                isActive ? "text-indigo-400" : "text-zinc-500"
                              }`}
                            />
                            {item.label}
                          </span>
                          {item.key === "leads" ? (
                            <span className="rounded-full bg-zinc-800 px-2 py-0.5 font-mono text-[10px] text-zinc-300 tabular-nums">
                              {leadsCount}
                            </span>
                          ) : item.badge ? (
                            <span className="rounded bg-indigo-500/20 px-1.5 py-0.5 text-[10px] text-indigo-300">
                              {item.badge}
                            </span>
                          ) : null}
                        </button>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </nav>

          {/* Workspace Footer */}
          <div className="border-t border-zinc-800/80 p-3 text-xs">
            <div className="rounded-lg border border-zinc-800/80 bg-zinc-900/50 p-2.5">
              <div className="flex items-center justify-between">
                <span className="font-medium text-zinc-200">
                  MENA Intelligence HQ
                </span>
                <span
                  className={`h-2 w-2 rounded-full ${
                    apiConnected ? "bg-emerald-400" : "bg-rose-400"
                  }`}
                  title={
                    apiConnected
                      ? "FastAPI Backend Connected"
                      : "Backend Unreachable"
                  }
                />
              </div>
              <div className="mt-1 flex items-center justify-between text-[11px] text-zinc-400">
                <span>Role: Owner</span>
                <span className="uppercase">{mode} mode</span>
              </div>
            </div>
          </div>
        </aside>

        {/* Main Content Column */}
        <div className="flex min-w-0 flex-1 flex-col">
          {/* Top Bar */}
          <header className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800/80 bg-zinc-950/90 px-4 py-3 backdrop-blur sm:px-6">
            <div className="min-w-0">
              <div className="flex items-center gap-2.5">
                <h1 className="text-base font-semibold text-zinc-100">
                  {activeItem.label}
                </h1>
                <span className="hidden rounded-md border border-zinc-800 bg-zinc-900 px-2 py-0.5 text-[11px] text-zinc-400 sm:inline-block">
                  {activeItem.group}
                </span>
              </div>
              <p className="mt-0.5 truncate text-xs text-zinc-400">
                {activeItem.description}
              </p>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onSelectSection("discover")}
                className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white shadow-sm transition hover:bg-indigo-500"
              >
                + New Discovery Search
              </button>
              <button
                type="button"
                onClick={() => onSelectSection("exports")}
                className="rounded-lg border border-zinc-800 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 transition hover:border-zinc-700"
              >
                Export Leads
              </button>
            </div>
          </header>

          {/* Mobile Horizontal Section Switcher */}
          <nav
            aria-label="Mobile Navigation"
            className="flex gap-1 overflow-x-auto border-b border-zinc-800 bg-zinc-900/60 px-3 py-2 md:hidden"
          >
            {NAV_ITEMS.map((item) => {
              const isActive = activeSection === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  aria-current={isActive ? "page" : undefined}
                  onClick={() => onSelectSection(item.key)}
                  className={`shrink-0 rounded-md px-2.5 py-1.5 text-xs font-medium ${
                    isActive
                      ? "bg-indigo-600 text-white"
                      : "text-zinc-400 hover:text-zinc-200"
                  }`}
                >
                  {item.label}
                </button>
              );
            })}
          </nav>

          <main className="flex-1 p-4 sm:p-6">{children}</main>
        </div>
      </div>
    </div>
  );
}
