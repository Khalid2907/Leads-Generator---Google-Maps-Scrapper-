import type { TeamMember } from "@/lib/types";

export function TeamSection({ teamMembers }: { teamMembers: TeamMember[] }) {
  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-zinc-800 bg-zinc-900/40 p-5">
        <h2 className="text-base font-semibold text-zinc-100">
          Workspace team members
        </h2>
        <p className="mt-1 text-xs text-zinc-400">
          The demo lists sample members, their roles, and assigned leads.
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
  );
}
