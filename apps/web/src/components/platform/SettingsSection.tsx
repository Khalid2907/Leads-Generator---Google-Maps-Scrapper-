import type { ProviderInfo } from "@/lib/types";

export function SettingsSection({ providers }: { providers: ProviderInfo[] }) {
  return (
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
  );
}
