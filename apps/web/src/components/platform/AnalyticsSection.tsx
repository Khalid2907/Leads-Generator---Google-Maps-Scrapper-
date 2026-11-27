import type { AnalyticsOverview } from "@/lib/types";

export function AnalyticsSection({ analytics }: { analytics: AnalyticsOverview | null }) {
  return (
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
  );
}
