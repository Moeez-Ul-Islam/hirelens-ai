"use client";
import Link from "next/link";
import { useCallback, useEffect, useState, type FormEvent } from "react";
import Shell from "@/components/Shell";
import { btnPrimary, Card, Chip, EmptyState, ErrorState, inputCls, labelCls, PageHeader, ScoreBadge, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate, parseSkillList } from "@/lib/format";
import type { Job } from "@/lib/types";

export default function JobsPage() {
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [mustHave, setMustHave] = useState("");
  const [preferred, setPreferred] = useState("");
  const [minYears, setMinYears] = useState("");
  const [education, setEducation] = useState("");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try { setJobs(await api.jobs()); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not load jobs."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(""); setNotice("");
    if (!title.trim()) { setFormError("Give the job a title."); return; }
    const years = minYears.trim() === "" ? null : Number(minYears);
    if (years !== null && (Number.isNaN(years) || years < 0)) { setFormError("Minimum experience must be a number of years."); return; }
    setBusy(true);
    try {
      const created = await api.createJob({
        title: title.trim(),
        description: description.trim(),
        must_have_skills: parseSkillList(mustHave),
        preferred_skills: parseSkillList(preferred),
        min_experience_years: years,
        education: education.trim() || null,
      });
      setJobs((prev) => [created, ...prev.filter((j) => j.id !== created.id)]);
      setTitle(""); setDescription(""); setMustHave(""); setPreferred(""); setMinYears(""); setEducation("");
      setNotice(`Job “${created.title}” created. Open it to match candidates.`);
    } catch (err) {
      setFormError(err instanceof Error ? err.message : "Could not create the job.");
    } finally { setBusy(false); }
  };

  return (
    <Shell>
      <PageHeader
        eyebrow="Roles"
        title="Jobs"
        subtitle="Define a role once with its must have and preferred skills. Then match any candidate to get a score with clear evidence."
      />
      <div className="grid items-start gap-6 lg:grid-cols-5">
        <Card className="px-6 py-6 sm:px-8 lg:sticky lg:top-28 lg:col-span-2">
          <h2 className="text-base font-semibold">Create a job</h2>
          <form onSubmit={submit} className="mt-5 space-y-4">
            <div>
              <label htmlFor="title" className={labelCls}>Job title</label>
              <input id="title" required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Junior AI Engineer" className={inputCls} />
            </div>
            <div>
              <label htmlFor="description" className={labelCls}>Description</label>
              <textarea id="description" rows={4} value={description} onChange={(e) => setDescription(e.target.value)}
                placeholder="What will this person do? Paste the key responsibilities and requirements." className={`${inputCls} resize-y`} />
            </div>
            <div>
              <label htmlFor="must" className={labelCls}>Must have skills</label>
              <input id="must" value={mustHave} onChange={(e) => setMustHave(e.target.value)} placeholder="Python, Django, PostgreSQL" className={inputCls} />
              <p className="mt-1.5 text-xs text-muted dark:text-white/50">Separate skills with commas.</p>
            </div>
            <div>
              <label htmlFor="preferred" className={labelCls}>Preferred skills</label>
              <input id="preferred" value={preferred} onChange={(e) => setPreferred(e.target.value)} placeholder="Docker, LangChain, React" className={inputCls} />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="years" className={labelCls}>Min. years</label>
                <input id="years" type="number" min="0" step="0.5" value={minYears} onChange={(e) => setMinYears(e.target.value)} placeholder="1" className={inputCls} />
              </div>
              <div>
                <label htmlFor="education" className={labelCls}>Education</label>
                <input id="education" value={education} onChange={(e) => setEducation(e.target.value)} placeholder="BS Computer Science" className={inputCls} />
              </div>
            </div>
            {formError && <p role="alert" className="rounded-lg bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700 ring-1 ring-inset ring-rose-200 dark:bg-rose-400/10 dark:text-rose-300 dark:ring-rose-400/25">{formError}</p>}
            {notice && <p role="status" className="rounded-lg bg-accent-faint px-3.5 py-2.5 text-sm text-accent-dark ring-1 ring-inset ring-accent/20 dark:bg-accent/10 dark:text-teal-200">{notice}</p>}
            <button type="submit" disabled={busy} className={`${btnPrimary} w-full py-3`}>{busy ? "Creating job…" : "Create job"}</button>
          </form>
        </Card>

        <div className="lg:col-span-3">
          {loading && <Spinner label="Loading jobs" />}
          {!loading && error && <ErrorState message={error} onRetry={() => void load()} />}
          {!loading && !error && jobs.length === 0 && (
            <Card>
              <EmptyState title="No jobs yet" body="Create your first job with the form. Its requirements will drive every match score." />
            </Card>
          )}
          {!loading && !error && jobs.length > 0 && (
            <div className="space-y-4">
              {jobs.map((job) => {
                const best = job.matches?.length ? Math.max(...job.matches.map((m) => m.score)) : null;
                return (
                  <Card key={job.id} className="px-6 py-5 transition duration-300 hover:-translate-y-0.5 hover:border-accent/35 hover:shadow-lift">
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="min-w-0">
                        <Link href={`/jobs/${job.id}`} className="text-base font-semibold hover:text-accent">{job.title}</Link>
                        <p className="mt-1 text-[13px] text-muted dark:text-white/55">
                          Created {formatDate(job.created_at)}
                          {job.min_experience_years ? ` · ${job.min_experience_years}+ years` : ""}
                          {job.education ? ` · ${job.education}` : ""}
                          {job.matches?.length ? ` · ${job.matches.length} match${job.matches.length === 1 ? "" : "es"}` : ""}
                        </p>
                      </div>
                      {best !== null && <ScoreBadge score={best} />}
                    </div>
                    {job.description && (
                      <p className="mt-3 line-clamp-2 text-sm leading-relaxed text-muted dark:text-white/65">{job.description}</p>
                    )}
                    {!!job.must_have_skills?.length && (
                      <div className="mt-4 flex flex-wrap gap-1.5">
                        {job.must_have_skills.map((s) => <Chip key={s} tone="matched">{s}</Chip>)}
                        {job.preferred_skills?.map((s) => <Chip key={s}>{s}</Chip>)}
                      </div>
                    )}
                  </Card>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </Shell>
  );
}
