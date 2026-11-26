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

export const NAV_ITEMS: {
  key: NavSection;
  label: string;
  badge?: string;
  icon: React.ComponentType<{ className?: string }>;
}[] = [
  { key: "dashboard", label: "Dashboard", icon: LayoutDashboard },
  { key: "discover", label: "Discover Leads", badge: "Quadtree", icon: Compass },
  { key: "leads", label: "My Leads", icon: Building2 },
  { key: "projects", label: "Search Projects", icon: FolderKanban },
  { key: "maps", label: "Maps Explorer", icon: Map },
  { key: "enrichment", label: "Enrichment", icon: Sparkles },
  { key: "analytics", label: "Analytics", icon: BarChart3 },
  { key: "exports", label: "Exports", icon: Download },
  { key: "team", label: "Team & RBAC", icon: Users },
  { key: "settings", label: "Settings", icon: Settings },
];

interface AppShellProps {
  activeSection: NavSection;
  onSelectSection: (section: NavSection) => void;
  mode: "demo" | "live";
  leadsCount: number;
  apiConnected: boolean;
  children: React.ReactNode;
}

export function AppShell({
  activeSection,
  onSelectSection,
  mode,
  leadsCount,
  apiConnected,
  children,
}: AppShellProps) {
  return (
    <div className="flex min-h-screen flex-col bg-zinc-950 text-zinc-100">
      {/* Persistent Mode & Policy Transparency Banner */}
      {mode === "demo" && (
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-amber-500/20 bg-amber-500/10 px-4 py-1.5 text-xs text-amber-200">
          <div className="flex items-center gap-2">
            <ShieldAlert className="h-3.5 w-3.5 text-amber-400" />
            <span>
              <strong>DEMO MODE ACTIVE:</strong> Synthetic businesses are prefixed with{" "}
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

      <div className="flex flex-1">
        {/* Desktop & Tablet Sidebar Navigation */}
        <aside className="hidden w-60 shrink-0 flex-col border-r border-zinc-800/80 bg-zinc-950 md:flex">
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
                  Lead Intelligence OS
                </div>
              </div>
            </div>
          </div>

          <nav
            aria-label="Primary Navigation"
            className="flex-1 space-y-0.5 px-2.5 py-3"
          >
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const isActive = activeSection === item.key;
              return (
                <button
                  key={item.key}
                  type="button"
                  onClick={() => onSelectSection(item.key)}
                  className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-xs font-medium transition ${
                    isActive
                      ? "bg-indigo-600/15 text-indigo-300 ring-1 ring-indigo-500/30"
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
                    apiConnected ? "bg-emerald-400" : "bg-amber-400"
                  }`}
                  title={
                    apiConnected
                      ? "FastAPI Backend Connected"
                      : "Local Fallback Active"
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
          <header className="flex flex-wrap items-center justify-between gap-3 border-b border-zinc-800/80 bg-zinc-950/90 px-5 py-3 backdrop-blur">
            <div className="flex items-center gap-3">
              <h1 className="text-sm font-semibold text-zinc-100">
                {NAV_ITEMS.find((n) => n.key === activeSection)?.label}
              </h1>
              <span className="hidden rounded-md border border-zinc-800 bg-zinc-900 px-2 py-0.5 text-[11px] text-zinc-400 sm:inline-block">
                Workspace: MapLead MENA Intelligence HQ
              </span>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => onSelectSection("discover")}
                className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white shadow-sm transition hover:bg-indigo-500"
              >
                + New Spatial Discovery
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
          <div className="flex gap-1 overflow-x-auto border-b border-zinc-800 bg-zinc-900/60 px-3 py-2 md:hidden">
            {NAV_ITEMS.map((item) => (
              <button
                key={item.key}
                type="button"
                onClick={() => onSelectSection(item.key)}
                className={`shrink-0 rounded-md px-2.5 py-1 text-xs font-medium ${
                  activeSection === item.key
                    ? "bg-indigo-600 text-white"
                    : "text-zinc-400"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          <main className="flex-1 p-5">{children}</main>
        </div>
      </div>
    </div>
  );
}
