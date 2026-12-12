"use client";
import Link from "next/link";
import type { ReactNode } from "react";
import { formatScore, initials, normalizeScore, scoreTone } from "@/lib/format";
import { statusLabel } from "@/lib/types";

export function Card({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <section className={`rounded-xl2 border border-line/90 bg-white/90 shadow-soft backdrop-blur dark:border-white/10 dark:bg-white/[0.045] ${className}`}>
      {children}
    </section>
  );
}

export function PageHeader({ title, subtitle, action, eyebrow }: { title: string; subtitle?: string; action?: ReactNode; eyebrow?: string }) {
  return (
    <div className="mb-8 flex flex-wrap items-end justify-between gap-5">
      <div className="min-w-0">
        {eyebrow && <p className="mb-2 text-xs font-semibold uppercase tracking-[0.14em] text-accent">{eyebrow}</p>}
        <h1 className="text-[32px] font-semibold leading-[1.08] tracking-tight text-ink dark:text-white sm:text-[36px]">{title}</h1>
        {subtitle && <p className="mt-2.5 max-w-2xl text-[15px] leading-relaxed text-muted dark:text-white/62">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}

const btnBase = "inline-flex min-h-11 items-center justify-center gap-2 rounded-full px-5 py-2.5 text-sm font-semibold transition duration-200 focus:outline-none focus-visible:ring-2 focus-visible:ring-accent/50 disabled:cursor-not-allowed disabled:opacity-55";
export const btnPrimary = `${btnBase} bg-accent text-white shadow-lift hover:-translate-y-px hover:bg-accent-dark active:translate-y-0`;
export const btnGhost = `${btnBase} border border-line bg-white/80 text-ink hover:border-accent/40 hover:text-accent dark:border-white/15 dark:bg-white/[0.04] dark:text-white dark:hover:border-teal-300/40 dark:hover:text-teal-200`;
export const inputCls = "min-h-11 w-full rounded-xl border border-line bg-white px-4 py-2.5 text-sm text-ink shadow-[inset_0_1px_2px_rgba(12,26,23,.03)] transition placeholder:text-muted/65 hover:border-accent/30 focus:border-accent focus:outline-none focus:ring-4 focus:ring-accent/15 dark:border-white/15 dark:bg-white/[0.04] dark:text-white dark:[color-scheme:dark]";
export const labelCls = "mb-2 block text-[13px] font-semibold text-ink dark:text-white/88";

export function Spinner({ label = "Loading" }: { label?: string }) {
  return (
    <div className="flex items-center gap-3 py-16 text-sm text-muted dark:text-white/60" role="status">
      <span className="h-5 w-5 animate-spin rounded-full border-2 border-accent/25 border-t-accent" />
      {label}…
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Card className="px-6 py-12 text-center">
      <p className="text-base font-semibold text-ink dark:text-white">Something went wrong</p>
      <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-muted dark:text-white/60">{message}</p>
      {onRetry && <button onClick={onRetry} className={`${btnPrimary} mt-5`}>Try again</button>}
    </Card>
  );
}

export function EmptyState({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="px-6 py-14 text-center sm:py-16">
      <div className="mx-auto mb-5 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-accent-faint to-accent-soft/60 text-accent ring-1 ring-inset ring-accent/10 dark:from-accent/20 dark:to-accent/5 dark:ring-accent/20">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></svg>
      </div>
      <p className="text-base font-semibold text-ink dark:text-white">{title}</p>
      <p className="mx-auto mt-1.5 max-w-sm text-sm leading-relaxed text-muted dark:text-white/60">{body}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function SampleBadge() {
  return (
    <span title="Sample data for demonstration" className="inline-flex items-center rounded-full bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700 ring-1 ring-inset ring-amber-200 dark:bg-amber-400/10 dark:text-amber-300 dark:ring-amber-400/25">
      Sample
    </span>
  );
}

const STATUS_STYLES: Record<string, string> = {
  new: "bg-slate-50 text-slate-600 ring-slate-200 dark:bg-white/5 dark:text-white/70 dark:ring-white/15",
  screening: "bg-sky-50 text-sky-700 ring-sky-200 dark:bg-sky-400/10 dark:text-sky-300 dark:ring-sky-400/25",
  shortlisted: "bg-teal-50 text-teal-700 ring-teal-200 dark:bg-teal-400/10 dark:text-teal-300 dark:ring-teal-400/25",
  interview: "bg-violet-50 text-violet-700 ring-violet-200 dark:bg-violet-400/10 dark:text-violet-300 dark:ring-violet-400/25",
  offer: "bg-emerald-50 text-emerald-700 ring-emerald-200 dark:bg-emerald-400/10 dark:text-emerald-300 dark:ring-emerald-400/25",
  hired: "bg-emerald-600 text-white ring-emerald-600",
  rejected: "bg-rose-50 text-rose-600 ring-rose-200 dark:bg-rose-400/10 dark:text-rose-300 dark:ring-rose-400/25",
};

export function StatusPill({ status }: { status?: string | null }) {
  const key = (status || "new").toLowerCase();
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${STATUS_STYLES[key] || STATUS_STYLES.new}`}>
      {statusLabel(status)}
    </span>
  );
}

export function Avatar({ name, size = "md" }: { name?: string | null; size?: "sm" | "md" | "lg" }) {
  const dims = size === "lg" ? "h-14 w-14 text-lg" : size === "sm" ? "h-8 w-8 text-xs" : "h-10 w-10 text-sm";
  return (
    <span aria-hidden className={`inline-flex shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-accent-soft to-accent-faint font-semibold text-accent-dark ring-1 ring-inset ring-accent/15 dark:from-accent/25 dark:to-accent/10 dark:text-teal-200 ${dims}`}>
      {initials(name)}
    </span>
  );
}

export function ScoreBadge({ score, showBar = false }: { score?: number | null; showBar?: boolean }) {
  const tone = scoreTone(score);
  const n = normalizeScore(score);
  const styles = {
    strong: "bg-teal-600 text-white",
    good: "bg-teal-50 text-teal-700 ring-1 ring-inset ring-teal-200 dark:bg-teal-400/10 dark:text-teal-300 dark:ring-teal-400/25",
    fair: "bg-amber-50 text-amber-700 ring-1 ring-inset ring-amber-200 dark:bg-amber-400/10 dark:text-amber-300 dark:ring-amber-400/25",
    low: "bg-rose-50 text-rose-600 ring-1 ring-inset ring-rose-200 dark:bg-rose-400/10 dark:text-rose-300 dark:ring-rose-400/25",
    none: "bg-slate-50 text-slate-500 ring-1 ring-inset ring-slate-200 dark:bg-white/5 dark:text-white/50 dark:ring-white/15",
  }[tone];
  return (
    <span className="inline-flex items-center gap-2.5">
      <span className={`inline-flex min-w-[52px] items-center justify-center rounded-full px-2.5 py-1 text-xs font-semibold tabular-nums ${styles}`}>
        {n === null ? "No score" : formatScore(score)}
      </span>
      {showBar && n !== null && (
        <span className="hidden h-1.5 w-24 overflow-hidden rounded-full bg-line dark:bg-white/10 sm:block" aria-hidden>
          <span className="block h-full rounded-full bg-gradient-to-r from-accent to-teal-400 transition-[width] duration-700" style={{ width: `${n}%` }} />
        </span>
      )}
    </span>
  );
}

export function Chip({ children, tone = "neutral" }: { children: ReactNode; tone?: "neutral" | "matched" | "partial" | "missing" }) {
  const styles = {
    neutral: "bg-mist text-ink ring-line dark:bg-white/5 dark:text-white/80 dark:ring-white/10",
    matched: "bg-teal-50 text-teal-700 ring-teal-200 dark:bg-teal-400/10 dark:text-teal-300 dark:ring-teal-400/25",
    partial: "bg-amber-50 text-amber-700 ring-amber-200 dark:bg-amber-400/10 dark:text-amber-300 dark:ring-amber-400/25",
    missing: "bg-rose-50 text-rose-600 ring-rose-200 dark:bg-rose-400/10 dark:text-rose-300 dark:ring-rose-400/25",
  }[tone];
  return <span className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium ring-1 ring-inset ${styles}`}>{children}</span>;
}

export function BackLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link href={href} className="mb-6 inline-flex min-h-11 items-center gap-1.5 rounded-full text-sm font-semibold text-muted transition hover:text-accent dark:text-white/60 dark:hover:text-teal-300">
      <span aria-hidden>←</span> {children}
    </Link>
  );
}
