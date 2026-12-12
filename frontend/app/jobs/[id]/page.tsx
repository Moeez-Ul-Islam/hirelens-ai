"use client";
import Link from "next/link";
import { use, useCallback, useEffect, useState } from "react";
import MatchDetails from "@/components/MatchDetails";
import Shell from "@/components/Shell";
import { Avatar, BackLink, btnPrimary, Card, Chip, EmptyState, ErrorState, inputCls, SampleBadge, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import type { Candidate, Job, Match } from "@/lib/types";

function matchCandidate(match: Match): { id: string | number | null; name: string; isSample?: boolean } {
  if (match.candidate_name) {
    const id = match.candidate_id ?? (match.candidate && typeof match.candidate === "object" ? match.candidate.id : match.candidate ?? null);
    return { id: id ?? null, name: match.candidate_name };
  }
  if (match.candidate && typeof match.candidate === "object") {
    return { id: match.candidate.id, name: match.candidate.name || "Candidate", isSample: match.candidate.is_sample };
  }
  return { id: match.candidate_id ?? match.candidate ?? null, name: "Candidate" };
}

export default function JobDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [job, setJob] = useState<Job | null>(null);
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [selected, setSelected] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [j, c] = await Promise.all([api.job(id), api.candidates().catch(() => [] as Candidate[])]);
      setJob(j); setCandidates(c);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load this job.");
    } finally { setLoading(false); }
  }, [id]);

  useEffect(() => { void load(); }, [load]);

  const runMatch = async () => {
    if (!selected) return;
    setBusy(true); setNotice(""); setActionError("");
    try {
      const match = await api.matchCandidate(id, selected);
      const candidate = candidates.find((c) => String(c.id) === selected);
      const enriched: Match = {
        ...match,
        candidate_id: match.candidate_id ?? selected,
        candidate_name: match.candidate_name || candidate?.name,
      };
      setJob((prev) => {
        if (!prev) return prev;
        const rest = (prev.matches || []).filter((m) => String(matchCandidate(m).id) !== selected);
        return { ...prev, matches: [enriched, ...rest] };
      });
      setNotice(`Match complete for ${candidate?.name || "the candidate"}.`);
    } catch (e) {
      setActionError(e instanceof Error ? e.message : "Matching failed. Please try again.");
    } finally { setBusy(false); }
  };

  const ranked = job?.matches ? [...job.matches].sort((a, b) => b.score - a.score) : [];

  return (
    <Shell>
      <BackLink href="/jobs">Back to jobs</BackLink>
      {loading && <Spinner label="Loading job" />}
      {!loading && error && <ErrorState message={error} onRetry={() => void load()} />}
      {!loading && !error && job && (
        <div className="space-y-6">
          <Card className="px-6 py-6 sm:px-8">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="max-w-3xl">
                <h1 className="text-[28px] font-semibold tracking-tight">{job.title}</h1>
                <p className="mt-1.5 text-[13px] text-muted dark:text-white/55">
                  Created {formatDate(job.created_at)}
                  {job.min_experience_years ? ` · Minimum ${job.min_experience_years} years experience` : ""}
                  {job.education ? ` · ${job.education}` : ""}
                </p>
                {job.description && <p className="mt-4 whitespace-pre-line text-sm leading-relaxed text-muted dark:text-white/70">{job.description}</p>}
              </div>
              <Link href="/upload" className={btnPrimary}>Upload resume</Link>
            </div>
            <div className="mt-6 grid gap-5 border-t border-line pt-5 dark:border-white/10 sm:grid-cols-2">
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted dark:text-white/45">Must have skills</p>
                {job.must_have_skills?.length ? (
                  <div className="flex flex-wrap gap-1.5">{job.must_have_skills.map((s) => <Chip key={s} tone="matched">{s}</Chip>)}</div>
                ) : <p className="text-sm text-muted dark:text-white/55">None specified</p>}
              </div>
              <div>
                <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted dark:text-white/45">Preferred skills</p>
                {job.preferred_skills?.length ? (
                  <div className="flex flex-wrap gap-1.5">{job.preferred_skills.map((s) => <Chip key={s}>{s}</Chip>)}</div>
                ) : <p className="text-sm text-muted dark:text-white/55">None specified</p>}
              </div>
            </div>
          </Card>

          <Card className="px-6 py-6 sm:px-8">
            <h2 className="text-base font-semibold">Match a candidate</h2>
            <p className="mt-1.5 text-sm leading-relaxed text-muted dark:text-white/60">
              Pick someone from your pipeline to score them against these requirements.
            </p>
            {candidates.length === 0 ? (
              <p className="mt-4 text-sm text-muted dark:text-white/60">
                No candidates yet. <Link href="/upload" className="font-medium text-accent hover:underline">Upload a resume first</Link>.
              </p>
            ) : (
              <div className="mt-4 flex flex-wrap gap-3">
                <div className="min-w-[260px] flex-1">
                  <label htmlFor="candidate" className="sr-only">Select a candidate</label>
                  <select id="candidate" value={selected} onChange={(e) => setSelected(e.target.value)} className={inputCls}>
                    <option value="">Select a candidate…</option>
                    {candidates.map((c) => (
                      <option key={c.id} value={String(c.id)}>{c.name}{c.is_sample ? " (sample)" : ""}{c.headline ? ` — ${c.headline}` : ""}</option>
                    ))}
                  </select>
                </div>
                <button onClick={() => void runMatch()} disabled={!selected || busy} className={btnPrimary}>
                  {busy ? "Matching…" : "Run match"}
                </button>
              </div>
            )}
            {notice && <p role="status" className="mt-4 rounded-lg bg-accent-faint px-3.5 py-2.5 text-sm text-accent-dark ring-1 ring-inset ring-accent/20 dark:bg-accent/10 dark:text-teal-200">{notice}</p>}
            {actionError && <p role="alert" className="mt-4 rounded-lg bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700 ring-1 ring-inset ring-rose-200 dark:bg-rose-400/10 dark:text-rose-300 dark:ring-rose-400/25">{actionError}</p>}
          </Card>

          <Card className="px-6 py-6 sm:px-8">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-lg font-semibold">Ranked matches</h2>
              <span className="text-sm text-muted dark:text-white/55">{ranked.length} scored</span>
            </div>
            {ranked.length === 0 ? (
              <EmptyState
                title="No matches yet"
                body="Run a match above, or upload a resume with this job selected, and ranked results will appear here."
              />
            ) : (
              <div className="mt-5 space-y-5">
                {ranked.map((match, i) => {
                  const cand = matchCandidate(match);
                  const known = candidates.find((c) => String(c.id) === String(cand.id));
                  return (
                    <div key={match.id ?? `${cand.id}-${i}`} className="rounded-2xl border border-line/90 bg-white/60 px-5 py-5 transition hover:border-accent/30 dark:border-white/10 dark:bg-white/[0.02]">
                      <div className="mb-4 flex flex-wrap items-center gap-3">
                        <span className="flex h-7 w-7 items-center justify-center rounded-full bg-accent-faint text-[13px] font-semibold text-accent dark:bg-accent/15" aria-label={`Rank ${i + 1}`}>{i + 1}</span>
                        <Avatar name={cand.name} size="sm" />
                        {cand.id ? (
                          <Link href={`/candidates/${cand.id}`} className="text-sm font-semibold hover:text-accent">{cand.name}</Link>
                        ) : (
                          <p className="text-sm font-semibold">{cand.name}</p>
                        )}
                        {(cand.isSample || known?.is_sample) && <SampleBadge />}
                        {match.created_at && <span className="ml-auto text-xs text-muted dark:text-white/50">{formatDate(match.created_at)}</span>}
                      </div>
                      <MatchDetails match={match} />
                    </div>
                  );
                })}
              </div>
            )}
          </Card>
        </div>
      )}
    </Shell>
  );
}
