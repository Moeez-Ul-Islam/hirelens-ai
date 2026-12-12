"use client";
import Link from "next/link";
import { useEffect, useRef, useState, type DragEvent, type FormEvent } from "react";
import Shell from "@/components/Shell";
import { Avatar, btnGhost, btnPrimary, Card, Chip, inputCls, labelCls, PageHeader, SampleBadge, ScoreBadge, StatusPill } from "@/components/ui";
import { api } from "@/lib/api";
import type { Candidate, Job } from "@/lib/types";

const MAX_BYTES = 10 * 1024 * 1024;

function validateFile(file: File): string {
  const ok = /\.(pdf|docx)$/i.test(file.name);
  if (!ok) return "Please choose a PDF or DOCX resume.";
  if (file.size === 0) return "That file is empty. Please choose another resume.";
  if (file.size > MAX_BYTES) return "That file is larger than 10 MB. Please upload a smaller resume.";
  return "";
}

export default function UploadPage() {
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [jobId, setJobId] = useState("");
  const [jobs, setJobs] = useState<Job[]>([]);
  const [dragging, setDragging] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<Candidate | null>(null);
  const [queued, setQueued] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => { api.jobs().then(setJobs).catch(() => setJobs([])); }, []);

  const pick = (next: File | null) => {
    setError(""); setResult(null); setQueued(false);
    if (!next) { setFile(null); return; }
    const problem = validateFile(next);
    if (problem) { setError(problem); setFile(null); return; }
    setFile(next);
  };

  const onDrop = (e: DragEvent) => {
    e.preventDefault(); setDragging(false);
    pick(e.dataTransfer.files?.[0] ?? null);
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!file) { setError("Choose a resume file first."); return; }
    setBusy(true); setError(""); setResult(null); setQueued(false);
    try {
      const upload = await api.uploadCandidate(file, { job_id: jobId || undefined, name: name || undefined });
      setResult({
        ...upload.candidate,
        latest_evaluation: upload.evaluation ?? upload.candidate.latest_evaluation,
        matches: upload.match ? [upload.match] : upload.candidate.matches,
      });
      setQueued(Boolean(upload.queued));
      setFile(null); setName("");
      if (inputRef.current) inputRef.current.value = "";
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed. Please try again.");
    } finally { setBusy(false); }
  };

  const evaluation = result?.latest_evaluation;
  const bestMatch = result?.matches?.length ? [...result.matches].sort((a, b) => b.score - a.score)[0] : null;

  return (
    <Shell>
      <PageHeader
        eyebrow="New candidate"
        title="Upload a resume"
        subtitle="Drop a PDF or DOCX resume. HireLens extracts the profile, evaluates key qualities, and can score the candidate against a job right away."
      />
      <div className="grid gap-6 lg:grid-cols-5">
        <Card className="px-6 py-6 sm:px-8 lg:col-span-3">
          <form onSubmit={submit} className="space-y-5">
            <div
              onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
              onDragLeave={() => setDragging(false)}
              onDrop={onDrop}
              className={`rounded-[24px] border-2 border-dashed px-6 py-14 text-center transition duration-300 ${dragging ? "scale-[1.01] border-accent bg-accent-faint shadow-lift dark:bg-accent/10" : "border-line bg-gradient-to-b from-mist/80 to-white dark:border-white/15 dark:from-white/[0.04] dark:to-transparent"}`}
            >
              <div className="mx-auto mb-5 flex h-16 w-16 items-center justify-center rounded-[20px] bg-gradient-to-br from-accent to-[#0a4f43] text-white shadow-lift" aria-hidden>
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12" /></svg>
              </div>
              {file ? (
                <>
                  <p className="break-all text-sm font-semibold">{file.name}</p>
                  <p className="mt-1 text-[13px] text-muted dark:text-white/55">{(file.size / 1024).toFixed(0)} KB · ready to evaluate</p>
                  <button type="button" onClick={() => pick(null)} className="mt-3 text-sm font-medium text-accent hover:underline">Remove file</button>
                </>
              ) : (
                <>
                  <p className="text-sm font-semibold">Drag and drop a resume here</p>
                  <p className="mt-1 text-[13px] text-muted dark:text-white/55">PDF or DOCX, up to 10 MB</p>
                  <button type="button" onClick={() => inputRef.current?.click()} className={`${btnGhost} mt-4`}>Browse files</button>
                </>
              )}
              <input ref={inputRef} type="file" accept=".pdf,.docx,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                className="sr-only" aria-label="Resume file"
                onChange={(e) => pick(e.target.files?.[0] ?? null)} />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="name" className={labelCls}>Candidate name <span className="font-normal text-muted">(optional)</span></label>
                <input id="name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Detected from resume if blank" className={inputCls} />
              </div>
              <div>
                <label htmlFor="job" className={labelCls}>Match against job <span className="font-normal text-muted">(optional)</span></label>
                <select id="job" value={jobId} onChange={(e) => setJobId(e.target.value)} className={inputCls}>
                  <option value="">No job, evaluate only</option>
                  {jobs.map((j) => <option key={j.id} value={String(j.id)}>{j.title}</option>)}
                </select>
              </div>
            </div>

            {error && <p role="alert" className="rounded-lg bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700 ring-1 ring-inset ring-rose-200 dark:bg-rose-400/10 dark:text-rose-300 dark:ring-rose-400/25">{error}</p>}
            <button type="submit" disabled={busy || !file} className={`${btnPrimary} w-full py-3 sm:w-auto sm:px-8`}>
              {busy ? "Uploading…" : "Upload and evaluate"}
            </button>
            {busy && (
              <div role="status">
                <div className="h-1.5 overflow-hidden rounded-full bg-line dark:bg-white/10" aria-hidden>
                  <div className="h-full w-1/3 animate-bar-slide rounded-full bg-gradient-to-r from-accent to-teal-400" />
                </div>
                <p className="mt-2.5 text-[13px] text-muted dark:text-white/55">Uploading securely to private storage. Evaluation may finish in the background.</p>
              </div>
            )}
          </form>
        </Card>

        <div className="lg:col-span-2">
          {result ? (
            <Card className="px-6 py-6">
              <p className="text-xs font-semibold uppercase tracking-wider text-accent">Upload complete</p>
              <div className="mt-4 flex items-start gap-3.5">
                <Avatar name={result.name} />
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="font-semibold">{result.name}</p>
                    {result.is_sample && <SampleBadge />}
                    <StatusPill status={result.status} />
                  </div>
                  <p className="mt-0.5 truncate text-[13px] text-muted dark:text-white/55">{result.headline || result.email || "Candidate added to your pipeline"}</p>
                </div>
              </div>
              {bestMatch && (
                <div className="mt-5 flex items-center justify-between rounded-xl bg-mist px-4 py-3.5 dark:bg-white/[0.04]">
                  <span className="text-sm text-muted dark:text-white/65">Job match</span>
                  <ScoreBadge score={bestMatch.score} showBar />
                </div>
              )}
              {!!evaluation?.key_qualities?.length && (
                <div className="mt-5">
                  <p className="text-sm font-semibold">Key qualities found</p>
                  <ul className="mt-2.5 space-y-2">
                    {evaluation.key_qualities.slice(0, 4).map((q, i) => (
                      <li key={i} className="text-sm leading-relaxed">
                        <span className="font-medium">{q.quality}</span>
                        {q.evidence && <span className="text-muted dark:text-white/60"> — {q.evidence}</span>}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              {!!evaluation?.profile?.skills?.length && (
                <div className="mt-5 flex flex-wrap gap-1.5">
                  {evaluation.profile.skills.slice(0, 10).map((s) => <Chip key={s}>{s}</Chip>)}
                </div>
              )}
              {queued && !evaluation && (
                <p className="mt-4 text-sm leading-relaxed text-muted dark:text-white/60">
                  Evaluation is queued in the background. Refresh the candidate profile in a few moments to see the report.
                </p>
              )}
              {!queued && !evaluation && (
                <p className="mt-4 text-sm leading-relaxed text-muted dark:text-white/60">
                  The candidate was added. Open the profile to run the evaluation report.
                </p>
              )}
              <Link href={`/candidates/${result.id}`} className={`${btnPrimary} mt-6 w-full`}>View full evaluation</Link>
            </Card>
          ) : (
            <Card className="px-6 py-6">
              <h2 className="text-base font-semibold">What happens next</h2>
              <ol className="mt-4 space-y-4 text-sm leading-relaxed text-muted dark:text-white/65">
                {[
                  ["Profile extraction", "Name, contact details, skills, experience and education are read from the resume."],
                  ["Key quality evaluation", "Strengths, gaps, risks and interview questions are reported with evidence from the document."],
                  ["Job matching", "If you pick a job, you also get a match percentage with matched, partial and missing requirements."],
                ].map(([title, body], i) => (
                  <li key={title} className="flex gap-3.5">
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-accent-faint text-[13px] font-semibold text-accent dark:bg-accent/15">{i + 1}</span>
                    <span><span className="font-semibold text-ink dark:text-white">{title}. </span>{body}</span>
                  </li>
                ))}
              </ol>
              <p className="mt-5 border-t border-line pt-4 text-[13px] leading-relaxed text-muted dark:border-white/10 dark:text-white/55">
                Prefer email? Candidates can also arrive through your inbound email address in{" "}
                <Link href="/settings" className="font-medium text-accent hover:underline">Settings</Link>.
              </p>
            </Card>
          )}
        </div>
      </div>
    </Shell>
  );
}
