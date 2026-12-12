"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { Avatar, btnGhost, btnPrimary, Card, EmptyState, ErrorState, PageHeader, SampleBadge, ScoreBadge, Spinner, StatusPill } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate, formatScore } from "@/lib/format";
import { CANDIDATE_STATUSES, statusLabel, type DashboardStats } from "@/lib/types";

function bestScore(c: DashboardStats["recent_candidates"][number]): number | null {
  if (!c.matches?.length) return null;
  return Math.max(...c.matches.map((m) => m.score));
}

export default function OverviewPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try { setStats(await api.dashboard()); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not load your dashboard."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const cards = stats ? [
    { label: "Total candidates", value: String(stats.total_candidates ?? 0), hint: "Across all sources" },
    { label: "Evaluated", value: String(stats.evaluated ?? 0), hint: "With an evaluation report" },
    { label: "Shortlisted", value: String(stats.shortlisted ?? 0), hint: "Ready for the next stage" },
    { label: "Open jobs", value: String(stats.jobs ?? 0), hint: "Roles you are hiring for" },
    { label: "Average match", value: formatScore(stats.avg_match_score), hint: "Across scored matches" },
  ] : [];

  const pipeline = stats?.pipeline || {};
  const pipelineKeys = [
    ...CANDIDATE_STATUSES.filter((s) => s in pipeline),
    ...Object.keys(pipeline).filter((s) => !(CANDIDATE_STATUSES as readonly string[]).includes(s)),
  ];
  const pipelineMax = Math.max(1, ...Object.values(pipeline));

  return (
    <Shell>
      <PageHeader
        title="Overview"
        subtitle="Your hiring pipeline at a glance. Upload a resume or open a job to see evidence based evaluations and match scores."
        action={<Link href="/upload" className={btnPrimary}>Upload resume</Link>}
      />
      {loading && <Spinner label="Loading overview" />}
      {!loading && error && <ErrorState message={error} onRetry={() => void load()} />}
      {!loading && !error && stats && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            {cards.map((card) => (
              <Card key={card.label} className="px-5 py-5">
                <p className="text-[13px] font-medium text-muted dark:text-white/55">{card.label}</p>
                <p className="mt-2 text-[32px] font-semibold leading-none tracking-tight tabular-nums">{card.value}</p>
                <p className="mt-2 text-xs text-muted dark:text-white/50">{card.hint}</p>
              </Card>
            ))}
          </div>

          <div className="grid gap-6 lg:grid-cols-5">
            <Card className="px-6 py-6 lg:col-span-2">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">Pipeline</h2>
                <Link href="/candidates" className="text-sm font-medium text-accent hover:underline">View all</Link>
              </div>
              {pipelineKeys.length === 0 ? (
                <p className="mt-4 text-sm leading-relaxed text-muted dark:text-white/60">
                  No candidates yet. Upload your first resume and the pipeline will appear here.
                </p>
              ) : (
                <div className="mt-5 space-y-4">
                  {pipelineKeys.map((key) => (
                    <div key={key}>
                      <div className="mb-1.5 flex items-center justify-between text-sm">
                        <span className="text-muted dark:text-white/65">{statusLabel(key)}</span>
                        <span className="font-medium tabular-nums">{pipeline[key]}</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-line dark:bg-white/10" aria-hidden>
                        <div className="h-full rounded-full bg-accent" style={{ width: `${(pipeline[key] / pipelineMax) * 100}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card className="lg:col-span-3">
              <div className="flex items-center justify-between px-6 pt-6">
                <h2 className="text-base font-semibold">Recent candidates</h2>
                <Link href="/candidates" className="text-sm font-medium text-accent hover:underline">All candidates</Link>
              </div>
              {!stats.recent_candidates?.length ? (
                <EmptyState
                  title="No candidates yet"
                  body="Upload a resume PDF or DOCX and HireLens will extract the profile and evaluate key qualities."
                  action={<Link href="/upload" className={btnPrimary}>Upload a resume</Link>}
                />
              ) : (
                <ul className="divide-y divide-line px-2 py-3 dark:divide-white/10">
                  {stats.recent_candidates.map((c) => (
                    <li key={c.id}>
                      <Link href={`/candidates/${c.id}`} className="flex items-center gap-4 rounded-xl px-4 py-3.5 transition hover:bg-mist dark:hover:bg-white/5">
                        <Avatar name={c.name} />
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <p className="truncate text-sm font-semibold">{c.name}</p>
                            {c.is_sample && <SampleBadge />}
                          </div>
                          <p className="mt-0.5 truncate text-[13px] text-muted dark:text-white/55">
                            {c.headline || c.email || "Candidate"} · {formatDate(c.created_at)}
                          </p>
                        </div>
                        <div className="hidden sm:block"><StatusPill status={c.status} /></div>
                        <ScoreBadge score={bestScore(c)} />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
          </div>

          <Card className="flex flex-wrap items-center justify-between gap-4 px-6 py-5">
            <div>
              <h2 className="text-base font-semibold">Hiring for a new role?</h2>
              <p className="mt-1 text-sm text-muted dark:text-white/60">Add the requirements once, then match any candidate against them.</p>
            </div>
            <Link href="/jobs" className={btnGhost}>Create a job</Link>
          </Card>
        </div>
      )}
    </Shell>
  );
}
