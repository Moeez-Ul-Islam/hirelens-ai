"use client";
import Link from "next/link";
import { use, useCallback, useEffect, useState } from "react";
import MatchDetails from "@/components/MatchDetails";
import Shell from "@/components/Shell";
import { Avatar, BackLink, btnGhost, btnPrimary, Card, Chip, EmptyState, ErrorState, inputCls, labelCls, SampleBadge, Spinner, StatusPill } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { CANDIDATE_STATUSES, statusLabel, type Candidate, type Job, type Match } from "@/lib/types";

function ListSection({ title, items }: { title: string; items?: string[] }) {
  if (!items?.length) return null;
  return (
    <div>
      <h3 className="text-sm font-semibold">{title}</h3>
      <ul className="mt-2.5 space-y-2">
        {items.map((item, i) => (
          <li key={i} className="flex gap-2.5 text-sm leading-relaxed text-muted dark:text-white/70">
            <span className="mt-[9px] h-1.5 w-1.5 shrink-0 rounded-full bg-accent" aria-hidden />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function matchJobTitle(match: Match): string {
  if (match.job_title) return match.job_title;
  if (match.job && typeof match.job === "object" && match.job.title) return match.job.title;
  return "Job match";
}
function matchJobId(match: Match): string | number | null {
  if (match.job_id) return match.job_id;
  if (match.job && typeof match.job === "object") return match.job.id;
  if (typeof match.job === "number" || typeof match.job === "string") return match.job;
  return null;
}

export default function CandidateDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [candidate, setCandidate] = useState<Candidate | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [selectedJob, setSelectedJob] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [actionError, setActionError] = useState("");
  const [busy, setBusy] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const [c, j] = await Promise.all([api.candidate(id), api.jobs().catch(() => [] as Job[])]);
      setCandidate(c); setJobs(j);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load this candidate.");
    } finally { setLoading(false); }
  }, [id]);

  useEffect(() => { void load(); }, [load]);

  const run = async (key: string, fn: () => Promise<string>) => {
    setBusy(key); setActionError(""); setNotice("");
    try { setNotice(await fn()); }
    catch (e) { setActionError(e instanceof Error ? e.message : "That action failed. Please try again."); }
    finally { setBusy(null); }
  };

  const changeStatus = (status: string) => run("status", async () => {
    const updated = await api.updateCandidateStatus(id, status);
    setCandidate((prev) => (prev ? { ...prev, ...updated, status: updated.status || status } : prev));
    return `Status updated to ${statusLabel(status)}.`;
  });

  const reevaluate = () => run("evaluate", async () => {
    const evaluation = await api.evaluateCandidate(id);
    setCandidate((prev) => (prev ? { ...prev, latest_evaluation: evaluation } : prev));
    return "Evaluation refreshed from the latest resume.";
  });

  const matchAgainstJob = () => {
    if (!selectedJob) return;
    void run("match", async () => {
      const match = await api.matchCandidate(selectedJob, id);
      const job = jobs.find((j) => String(j.id) === selectedJob);
      const enriched: Match = { ...match, job_id: match.job_id ?? selectedJob, job_title: match.job_title || job?.title };
      setCandidate((prev) => {
        if (!prev) return prev;
        const rest = (prev.matches || []).filter((m) => String(matchJobId(m)) !== selectedJob);
        return { ...prev, matches: [enriched, ...rest] };
      });
      return `Matched against ${job?.title || "the selected job"}.`;
    });
  };

  const evaluation = candidate?.latest_evaluation;
  const profile = evaluation?.profile;
  const education = Array.isArray(profile?.education) ? profile.education.join(" · ") : profile?.education;
  const projects = (profile?.projects || []).map((p) =>
    typeof p === "string" ? p : [p.name || p.title, p.description].filter(Boolean).join(" — "),
  ).filter(Boolean);
  const downloadResume = () => run("download", async () => {
    await api.downloadResume(id);
    return "Resume download started.";
  });

  return (
    <Shell>
      <BackLink href="/candidates">Back to candidates</BackLink>
      {loading && <Spinner label="Loading candidate" />}
      {!loading && error && <ErrorState message={error} onRetry={() => void load()} />}
      {!loading && !error && candidate && (
        <div className="space-y-6">
          <Card className="px-6 py-6 sm:px-8">
            <div className="flex flex-wrap items-start justify-between gap-5">
              <div className="flex items-start gap-4">
                <Avatar name={candidate.name} size="lg" />
                <div>
                  <div className="flex flex-wrap items-center gap-2.5">
                    <h1 className="text-[28px] font-semibold tracking-tight">{candidate.name}</h1>
                    {candidate.is_sample && <SampleBadge />}
                    <StatusPill status={candidate.status} />
                  </div>
                  {candidate.headline && <p className="mt-1 text-sm text-muted dark:text-white/65">{candidate.headline}</p>}
                  <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-muted dark:text-white/55">
                    {candidate.email && <span>{candidate.email}</span>}
                    {candidate.phone && <span>{candidate.phone}</span>}
                    <span>Source: {candidate.source ? statusLabel(candidate.source) : "—"}</span>
                    <span>Added {formatDate(candidate.created_at)}</span>
                  </p>
                </div>
              </div>
              <button onClick={() => void reevaluate()} disabled={busy !== null} className={btnPrimary}>
                {busy === "evaluate" ? "Evaluating…" : evaluation ? "Re-evaluate resume" : "Evaluate resume"}
              </button>
            </div>

            <div className="mt-6 flex flex-wrap items-end gap-3 border-t border-line pt-5 dark:border-white/10">
              <div className="w-56">
                <label htmlFor="status" className={labelCls}>Pipeline status</label>
                <select id="status" value={(candidate.status || "new").toLowerCase()} disabled={busy !== null}
                  onChange={(e) => void changeStatus(e.target.value)} className={inputCls}>
                  {CANDIDATE_STATUSES.map((s) => <option key={s} value={s}>{statusLabel(s)}</option>)}
                  {!(CANDIDATE_STATUSES as readonly string[]).includes((candidate.status || "").toLowerCase()) && candidate.status && (
                    <option value={candidate.status.toLowerCase()}>{statusLabel(candidate.status)}</option>
                  )}
                </select>
              </div>
              <button type="button" onClick={() => void downloadResume()} disabled={busy !== null} className={btnGhost}>
                {busy === "download" ? "Downloading…" : "Download resume"}
              </button>
            </div>
            {notice && <p role="status" className="mt-4 rounded-lg bg-accent-faint px-3.5 py-2.5 text-sm text-accent-dark ring-1 ring-inset ring-accent/20 dark:bg-accent/10 dark:text-teal-200">{notice}</p>}
            {actionError && <p role="alert" className="mt-4 rounded-lg bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700 ring-1 ring-inset ring-rose-200 dark:bg-rose-400/10 dark:text-rose-300 dark:ring-rose-400/25">{actionError}</p>}
          </Card>

          <div className="grid gap-6 lg:grid-cols-5">
            <Card className="px-6 py-6 sm:px-8 lg:col-span-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="text-lg font-semibold">Evaluation report</h2>
                {evaluation?.method && <span className="text-xs text-muted dark:text-white/50">Method: {statusLabel(evaluation.method)}</span>}
              </div>
              {!evaluation ? (
                <EmptyState
                  title="Not evaluated yet"
                  body="Run an evaluation to extract key qualities, strengths, gaps and interview questions from this resume."
                  action={<button onClick={() => void reevaluate()} disabled={busy !== null} className={btnPrimary}>{busy === "evaluate" ? "Evaluating…" : "Evaluate resume"}</button>}
                />
              ) : (
                <div className="mt-6 space-y-7">
                  {!!evaluation.key_qualities?.length && (
                    <div>
                      <h3 className="text-sm font-semibold">Key qualities</h3>
                      <div className="mt-3 space-y-3">
                        {evaluation.key_qualities.map((q, i) => (
                          <div key={i} className="rounded-r-2xl border-l-[3px] border-accent bg-mist/80 px-5 py-4 dark:bg-white/[0.04]">
                            <p className="text-sm font-semibold">{q.quality}</p>
                            {q.evidence && <p className="mt-1 text-sm leading-relaxed text-muted dark:text-white/65">{q.evidence}</p>}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                  <div className="grid gap-7 sm:grid-cols-2">
                    <ListSection title="Strengths" items={evaluation.strengths} />
                    <ListSection title="Gaps" items={evaluation.gaps} />
                    <ListSection title="Risks to check" items={evaluation.risks} />
                    <ListSection title="Suggested interview questions" items={evaluation.interview_questions} />
                  </div>
                  {!evaluation.key_qualities?.length && !evaluation.strengths?.length && !evaluation.gaps?.length && (
                    <p className="text-sm text-muted dark:text-white/60">The evaluation completed without detailed findings. Try re-evaluating after confirming the resume text was extracted.</p>
                  )}
                </div>
              )}
            </Card>

            <div className="space-y-6 lg:col-span-2">
              <Card className="px-6 py-6">
                <h2 className="text-base font-semibold">Extracted profile</h2>
                {!profile ? (
                  <p className="mt-3 text-sm leading-relaxed text-muted dark:text-white/60">Profile details appear here after the first evaluation.</p>
                ) : (
                  <dl className="mt-4 space-y-4 text-sm">
                    {profile.experience_years !== undefined && profile.experience_years !== null && profile.experience_years !== "" && (
                      <div><dt className="text-xs font-semibold uppercase tracking-wider text-muted dark:text-white/45">Experience</dt>
                      <dd className="mt-1">{profile.experience_years} years</dd></div>
                    )}
                    {education && (
                      <div><dt className="text-xs font-semibold uppercase tracking-wider text-muted dark:text-white/45">Education</dt>
                      <dd className="mt-1 leading-relaxed">{education}</dd></div>
                    )}
                    {!!profile.skills?.length && (
                      <div><dt className="text-xs font-semibold uppercase tracking-wider text-muted dark:text-white/45">Skills</dt>
                      <dd className="mt-2 flex flex-wrap gap-1.5">{profile.skills.map((s) => <Chip key={s}>{s}</Chip>)}</dd></div>
                    )}
                    {!!projects.length && (
                      <div><dt className="text-xs font-semibold uppercase tracking-wider text-muted dark:text-white/45">Projects</dt>
                      <dd className="mt-1.5 space-y-1.5 leading-relaxed text-muted dark:text-white/70">
                        {projects.map((p, i) => <p key={i}>{p}</p>)}
                      </dd></div>
                    )}
                  </dl>
                )}
              </Card>

              <Card className="px-6 py-6">
                <h2 className="text-base font-semibold">Match against a job</h2>
                <p className="mt-1.5 text-sm leading-relaxed text-muted dark:text-white/60">Score this candidate against a role&apos;s requirements.</p>
                {jobs.length === 0 ? (
                  <p className="mt-4 text-sm text-muted dark:text-white/60">
                    No jobs yet. <Link href="/jobs" className="font-medium text-accent hover:underline">Create a job first</Link>.
                  </p>
                ) : (
                  <div className="mt-4 space-y-3">
                    <label htmlFor="job" className="sr-only">Select a job</label>
                    <select id="job" value={selectedJob} onChange={(e) => setSelectedJob(e.target.value)} className={inputCls}>
                      <option value="">Select a job…</option>
                      {jobs.map((j) => <option key={j.id} value={String(j.id)}>{j.title}</option>)}
                    </select>
                    <button onClick={matchAgainstJob} disabled={!selectedJob || busy !== null} className={`${btnPrimary} w-full`}>
                      {busy === "match" ? "Matching…" : "Run match"}
                    </button>
                  </div>
                )}
              </Card>
            </div>
          </div>

          <Card className="px-6 py-6 sm:px-8">
            <h2 className="text-lg font-semibold">Job matches</h2>
            {!candidate.matches?.length ? (
              <p className="mt-3 text-sm leading-relaxed text-muted dark:text-white/60">
                No job matches yet. Pick a job above to generate a match score with matched, partial and missing requirements.
              </p>
            ) : (
              <div className="mt-5 space-y-5">
                {[...candidate.matches].sort((a, b) => b.score - a.score).map((match, i) => {
                  const jobId = matchJobId(match);
                  return (
                    <div key={match.id ?? `${jobId}-${i}`} className="rounded-2xl border border-line/90 bg-white/60 px-5 py-5 transition hover:border-accent/30 dark:border-white/10 dark:bg-white/[0.02]">
                      <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                        {jobId ? (
                          <Link href={`/jobs/${jobId}`} className="text-sm font-semibold hover:text-accent">{matchJobTitle(match)}</Link>
                        ) : (
                          <p className="text-sm font-semibold">{matchJobTitle(match)}</p>
                        )}
                        {match.created_at && <span className="text-xs text-muted dark:text-white/50">{formatDate(match.created_at)}</span>}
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
