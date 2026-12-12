"use client";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import Shell from "@/components/Shell";
import { Avatar, btnPrimary, Card, EmptyState, ErrorState, inputCls, PageHeader, SampleBadge, ScoreBadge, Spinner, StatusPill } from "@/components/ui";
import { api } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { CANDIDATE_STATUSES, statusLabel, type Candidate } from "@/lib/types";

const SOURCES = ["upload", "email", "sample", "manual"];

export default function CandidatesPage() {
  const [candidates, setCandidates] = useState<Candidate[]>([]);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [source, setSource] = useState("");
  const [ordering, setOrdering] = useState("-created_at");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const requestId = useRef(0);

  const load = useCallback(async () => {
    const id = ++requestId.current;
    setLoading(true); setError("");
    try {
      const data = await api.candidates({ search: search.trim(), status, source, ordering });
      if (requestId.current === id) setCandidates(data);
    } catch (e) {
      if (requestId.current === id) setError(e instanceof Error ? e.message : "Could not load candidates.");
    } finally {
      if (requestId.current === id) setLoading(false);
    }
  }, [search, status, source, ordering]);

  useEffect(() => {
    const t = window.setTimeout(() => void load(), search ? 350 : 0);
    return () => window.clearTimeout(t);
  }, [load, search]);

  const hasFilters = Boolean(search || status || source);
  const clearFilters = () => { setSearch(""); setStatus(""); setSource(""); };

  return (
    <Shell>
      <PageHeader
        eyebrow="Pipeline"
        title="Candidates"
        subtitle="Search and filter everyone in your pipeline. Open a candidate to read the full evaluation report."
        action={<Link href="/upload" className={btnPrimary}>Upload resume</Link>}
      />

      <Card className="mb-6 px-5 py-5 sm:px-6">
        <div className="grid gap-3 md:grid-cols-[1fr_180px_180px_190px]">
          <div>
            <label htmlFor="search" className="sr-only">Search candidates</label>
            <input id="search" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search by name, email or headline…" className={inputCls} />
          </div>
          <div>
            <label htmlFor="status" className="sr-only">Filter by status</label>
            <select id="status" value={status} onChange={(e) => setStatus(e.target.value)} className={inputCls}>
              <option value="">All statuses</option>
              {CANDIDATE_STATUSES.map((s) => <option key={s} value={s}>{statusLabel(s)}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="source" className="sr-only">Filter by source</label>
            <select id="source" value={source} onChange={(e) => setSource(e.target.value)} className={inputCls}>
              <option value="">All sources</option>
              {SOURCES.map((s) => <option key={s} value={s}>{statusLabel(s)}</option>)}
            </select>
          </div>
          <div>
            <label htmlFor="ordering" className="sr-only">Sort candidates</label>
            <select id="ordering" value={ordering} onChange={(e) => setOrdering(e.target.value)} className={inputCls}>
              <option value="-created_at">Newest first</option>
              <option value="created_at">Oldest first</option>
              <option value="name">Name A to Z</option>
              <option value="-name">Name Z to A</option>
            </select>
          </div>
        </div>
        {hasFilters && (
          <button onClick={clearFilters} className="mt-3 text-sm font-medium text-accent hover:underline">Clear filters</button>
        )}
      </Card>

      {loading && <Spinner label="Loading candidates" />}
      {!loading && error && <ErrorState message={error} onRetry={() => void load()} />}
      {!loading && !error && (
        <Card className="overflow-hidden">
          {candidates.length === 0 ? (
            <EmptyState
              title={hasFilters ? "No candidates match those filters" : "No candidates yet"}
              body={hasFilters ? "Try a different search or clear the filters to see everyone." : "Upload a resume to add your first candidate and get an evaluation report."}
              action={hasFilters
                ? <button onClick={clearFilters} className={btnPrimary}>Clear filters</button>
                : <Link href="/upload" className={btnPrimary}>Upload a resume</Link>}
            />
          ) : (
            <div>
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-xs uppercase tracking-wider text-muted dark:border-white/10 dark:text-white/45">
                    <th className="px-4 py-4 font-medium sm:px-6">Candidate</th>
                    <th className="hidden px-4 py-4 font-medium sm:table-cell">Status</th>
                    <th className="hidden px-4 py-4 font-medium md:table-cell">Source</th>
                    <th className="px-4 py-4 font-medium">Best match</th>
                    <th className="hidden px-6 py-4 text-right font-medium sm:table-cell">Added</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line dark:divide-white/10">
                  {candidates.map((c) => {
                    const best = c.matches?.length ? Math.max(...c.matches.map((m) => m.score)) : null;
                    return (
                      <tr key={c.id} className="transition hover:bg-accent-faint/60 dark:hover:bg-white/[0.03]">
                        <td className="px-4 py-4 sm:px-6">
                          <Link href={`/candidates/${c.id}`} className="flex items-center gap-3.5">
                            <Avatar name={c.name} />
                            <span className="min-w-0">
                              <span className="flex flex-wrap items-center gap-2">
                                <span className="font-semibold">{c.name}</span>
                                {c.is_sample && <SampleBadge />}
                              </span>
                              <span className="mt-0.5 block max-w-[180px] truncate sm:max-w-[320px] text-[13px] text-muted dark:text-white/55">
                                {c.headline || c.email || "No headline"}
                              </span>
                            </span>
                          </Link>
                        </td>
                        <td className="hidden px-4 py-4 sm:table-cell"><StatusPill status={c.status} /></td>
                        <td className="hidden px-4 py-4 text-muted dark:text-white/60 md:table-cell">{c.source ? statusLabel(c.source) : "—"}</td>
                        <td className="px-4 py-4"><ScoreBadge score={best} /></td>
                        <td className="hidden px-6 py-4 text-right tabular-nums text-muted dark:text-white/60 sm:table-cell">{formatDate(c.created_at)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}
      {!loading && !error && candidates.length > 0 && (
        <p className="mt-4 text-[13px] text-muted dark:text-white/50">{candidates.length} candidate{candidates.length === 1 ? "" : "s"} shown</p>
      )}
    </Shell>
  );
}
