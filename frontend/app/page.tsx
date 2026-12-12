"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { Avatar, btnPrimary, Card, EmptyState, ErrorState, SampleBadge, ScoreBadge, Spinner, StatusPill } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { api } from "@/lib/api";
import { formatDate, formatScore } from "@/lib/format";
import { CANDIDATE_STATUSES, statusLabel, type DashboardStats } from "@/lib/types";

function bestScore(c: DashboardStats["recent_candidates"][number]): number | null {
  if (!c.matches?.length) return null;
  return Math.max(...c.matches.map((m) => m.score));
}

export default function OverviewPage() {
  const { user, workspace } = useAuth();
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
      <section className="relative mb-6 overflow-hidden rounded-[28px] bg-ink px-6 py-8 text-white shadow-lift dark:ring-1 dark:ring-white/10 sm:px-9 sm:py-10">
        <div className="pointer-events-none absolute -right-24 -top-32 h-80 w-80 rounded-full bg-accent/40 blur-3xl" aria-hidden />
        <div className="pointer-events-none absolute -bottom-36 left-1/3 h-72 w-72 rounded-full bg-teal-400/15 blur-3xl" aria-hidden />
        <div className="relative flex flex-wrap items-end justify-between gap-6">
          <div className="max-w-2xl">
            <p className="text-xs font-semibold uppercase tracking-[0.16em] text-teal-300">{workspace?.name || workspace?.company_name || "Your workspace"}</p>
            <h1 className="mt-3 text-[34px] font-semibold leading-[1.05] tracking-tight sm:text-[42px]">
              {user?.name ? `Welcome back, ${user.name.split(" ")[0]}.` : "Your hiring overview."}
            </h1>
            <p className="mt-3 max-w-xl text-[15px] leading-relaxed text-white/68">
              Every resume, evaluation and match score in one calm place. Start with an upload, or define a role and let the evidence speak.
            </p>
          </div>
          <div className="flex flex-wrap gap-3">
            <Link href="/upload" className="inline-flex min-h-11 items-center rounded-full bg-white px-5 text-sm font-semibold text-ink shadow-lift transition hover:-translate-y-px hover:bg-teal-50">Upload resume</Link>
            <Link href="/jobs" className="inline-flex min-h-11 items-center rounded-full border border-white/25 px-5 text-sm font-semibold text-white transition hover:border-teal-300/60 hover:bg-white/5">Create a job</Link>
          </div>
        </div>
      </section>
      {loading && <Spinner label="Loading overview" />}
      {!loading && error && <ErrorState message={error} onRetry={() => void load()} />}
      {!loading && !error && stats && (
        <div className="space-y-6">
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
            {cards.map((card) => (
              <Card key={card.label} className="group px-5 py-5 transition duration-300 hover:-translate-y-0.5 hover:shadow-lift">
                <p className="text-[13px] font-medium text-muted dark:text-white/55">{card.label}</p>
                <p className="mt-2.5 text-[34px] font-semibold leading-none tracking-tight tabular-nums">{card.value}</p><span className="mt-3 block h-1 w-8 rounded-full bg-accent/70 transition-all duration-300 group-hover:w-12" aria-hidden />
                <p className="mt-2 text-xs text-muted dark:text-white/50">{card.hint}</p>
              </Card>
            ))}
          </div>

          <div className="grid min-w-0 gap-6 lg:grid-cols-5">
            <Card className="min-w-0 px-6 py-6 lg:col-span-2">
              <div className="flex items-center justify-between">
                <h2 className="text-base font-semibold">Pipeline</h2>
                <Link href="/candidates" className="text-sm font-medium text-accent hover:underline">View all</Link>
              </div>
              {pipelineKeys.length === 0 ? (
                <div className="mt-5 space-y-4">
                  {CANDIDATE_STATUSES.slice(0, 5).map((key) => (
                    <div key={key}>
                      <div className="mb-1.5 flex items-center justify-between text-sm">
                        <span className="text-muted dark:text-white/65">{statusLabel(key)}</span>
                        <span className="font-medium tabular-nums text-muted dark:text-white/50">0</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-line dark:bg-white/10" aria-hidden />
                    </div>
                  ))}
                  <p className="pt-1 text-[13px] leading-relaxed text-muted dark:text-white/55">Your pipeline stages are ready. The first uploaded resume will land here.</p>
                </div>
              ) : (
                <div className="mt-5 space-y-4">
                  {pipelineKeys.map((key) => (
                    <div key={key}>
                      <div className="mb-1.5 flex items-center justify-between text-sm">
                        <span className="text-muted dark:text-white/65">{statusLabel(key)}</span>
                        <span className="font-medium tabular-nums">{pipeline[key]}</span>
                      </div>
                      <div className="h-2 overflow-hidden rounded-full bg-line dark:bg-white/10" aria-hidden>
                        <div className="h-full rounded-full bg-gradient-to-r from-accent to-teal-400 transition-[width] duration-700" style={{ width: `${(pipeline[key] / pipelineMax) * 100}%` }} />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </Card>

            <Card className="min-w-0 overflow-hidden lg:col-span-3">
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
                      <Link href={`/candidates/${c.id}`} className="flex min-w-0 items-center gap-3 rounded-xl px-3 py-3.5 sm:gap-4 sm:px-4 transition hover:bg-mist dark:hover:bg-white/5">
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

          <div className="grid gap-4 md:grid-cols-3">
            {[
              { href: "/upload", step: "01", title: "Add a candidate", body: "Upload a PDF or DOCX resume and get an evidence based evaluation." },
              { href: "/jobs", step: "02", title: "Define the role", body: "Add must have and preferred skills once. Matching uses them every time." },
              { href: "/settings", step: "03", title: "Collect by email", body: "Share your inbound address so applications arrive evaluated, hands free." },
            ].map((a) => (
              <Link key={a.href} href={a.href} className="group rounded-xl2 border border-line/90 bg-white/90 px-6 py-6 shadow-soft backdrop-blur transition duration-300 hover:-translate-y-0.5 hover:border-accent/35 hover:shadow-lift dark:border-white/10 dark:bg-white/[0.045]">
                <span className="text-xs font-semibold tracking-[0.14em] text-accent">{a.step}</span>
                <span className="mt-2.5 flex items-center justify-between text-base font-semibold">{a.title}<span aria-hidden className="text-accent transition-transform duration-300 group-hover:translate-x-1">→</span></span>
                <span className="mt-1.5 block text-sm leading-relaxed text-muted dark:text-white/60">{a.body}</span>
              </Link>
            ))}
          </div>
        </div>
      )}
    </Shell>
  );
}
