"use client";
import { formatScore, normalizeScore } from "@/lib/format";
import type { Match } from "@/lib/types";
import { Chip, ScoreBadge } from "./ui";

function breakdownRows(match: Match): { label: string; score: number }[] {
  const b = match.breakdown;
  if (!b) return [];
  if (Array.isArray(b)) {
    return b
      .map((row) => ({ label: String(row.label || row.name || "Score"), score: normalizeScore(row.score) ?? 0 }))
      .filter((r) => r.label);
  }
  return Object.entries(b).map(([label, score]) => ({
    label: label.replace(/[_-]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase()),
    score: normalizeScore(typeof score === "number" ? score : Number(score)) ?? 0,
  }));
}

export default function MatchDetails({ match }: { match: Match }) {
  const rows = breakdownRows(match);
  const groups: { title: string; items?: string[]; tone: "matched" | "partial" | "missing" }[] = [
    { title: "Matched", items: match.matched, tone: "matched" },
    { title: "Partial", items: match.partial, tone: "partial" },
    { title: "Missing", items: match.missing, tone: "missing" },
  ];
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-3">
        <ScoreBadge score={match.score} showBar />
        <span className="text-sm text-muted dark:text-white/60">Overall match {formatScore(match.score)}</span>
      </div>
      {rows.length > 0 && (
        <div className="space-y-2.5">
          {rows.map((row) => (
            <div key={row.label} className="grid grid-cols-[104px_1fr_44px] sm:grid-cols-[150px_1fr_44px] items-center gap-3 text-[13px]">
              <span className="truncate text-muted dark:text-white/60">{row.label}</span>
              <span className="h-1.5 overflow-hidden rounded-full bg-line dark:bg-white/10" aria-hidden>
                <span className="block h-full rounded-full bg-gradient-to-r from-accent to-teal-400 transition-[width] duration-700" style={{ width: `${row.score}%` }} />
              </span>
              <span className="text-right font-medium tabular-nums">{row.score}%</span>
            </div>
          ))}
        </div>
      )}
      {groups.some((g) => g.items?.length) && (
        <div className="grid gap-4 sm:grid-cols-3">
          {groups.map((g) => (
            <div key={g.title}>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted dark:text-white/45">{g.title}</p>
              {g.items?.length ? (
                <div className="flex flex-wrap gap-1.5">{g.items.map((item) => <Chip key={item} tone={g.tone}>{item}</Chip>)}</div>
              ) : (
                <p className="text-sm text-muted dark:text-white/50">None</p>
              )}
            </div>
          ))}
        </div>
      )}
      {!!match.key_qualities?.length && (
        <div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted dark:text-white/45">Key qualities</p>
          <ul className="space-y-2">
            {match.key_qualities.map((q, i) => (
              <li key={`${q.quality}-${i}`} className="rounded-r-xl border-l-2 border-accent/50 bg-mist/70 px-3.5 py-2.5 text-sm leading-relaxed dark:bg-white/[0.03]">
                <span className="font-medium">{q.quality}</span>
                {q.evidence && <span className="text-muted dark:text-white/60"> — {q.evidence}</span>}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
