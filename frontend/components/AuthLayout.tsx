"use client";
import type { ReactNode } from "react";
import { Logo } from "./Logo";
import { DarkToggle } from "./Shell";

const POINTS = [
  ["Evidence first", "Key qualities are reported with the resume evidence behind them."],
  ["Clear match scores", "See matched, partial and missing requirements for every role."],
  ["Private by design", "Resumes stay inside your workspace, never on public links."],
];

export default function AuthLayout({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="mx-auto grid min-h-screen w-full max-w-7xl lg:grid-cols-[1.05fr_1fr]">
      <section className="relative m-3 hidden overflow-hidden rounded-[28px] bg-ink p-10 text-white shadow-lift lg:flex lg:flex-col dark:ring-1 dark:ring-white/10" aria-label="About HireLens AI">
        <div className="pointer-events-none absolute -right-32 -top-32 h-96 w-96 rounded-full bg-accent/35 blur-3xl" aria-hidden />
        <div className="pointer-events-none absolute -bottom-40 -left-24 h-96 w-96 rounded-full bg-teal-400/15 blur-3xl" aria-hidden />
        <div className="relative"><Logo light size="lg" /></div>
        <div className="relative mt-auto max-w-lg">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-teal-300">Hiring, with evidence</p>
          <h2 className="mt-4 text-[42px] font-semibold leading-[1.05] tracking-tight">Read less.<br />Decide better.</h2>
          <p className="mt-4 text-[15px] leading-relaxed text-white/68">
            HireLens turns incoming resumes into clear evaluation reports and job match scores, so your team spends time on people, not paperwork.
          </p>
          <ul className="mt-9 space-y-5">
            {POINTS.map(([head, body]) => (
              <li key={head} className="flex gap-3.5">
                <span className="mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-teal-400/15 text-teal-300 ring-1 ring-inset ring-teal-300/25" aria-hidden>
                  <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round"><path d="M5 12.5 10 17.5 19 7" /></svg>
                </span>
                <span className="text-sm leading-relaxed text-white/68"><strong className="font-semibold text-white">{head}. </strong>{body}</span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="flex flex-col px-5 py-6 sm:px-10">
        <div className="flex items-center justify-between">
          <span className="lg:invisible"><Logo /></span>
          <DarkToggle />
        </div>
        <div className="mx-auto flex w-full max-w-[440px] flex-1 animate-fade-up flex-col justify-center py-10">
          <h1 className="text-[32px] font-semibold leading-tight tracking-tight text-ink dark:text-white">{title}</h1>
          <p className="mt-2.5 text-[15px] leading-relaxed text-muted dark:text-white/62">{subtitle}</p>
          <div className="mt-8 rounded-xl2 border border-line/90 bg-white/90 p-6 shadow-soft backdrop-blur dark:border-white/10 dark:bg-white/[0.045] sm:p-8">
            {children}
          </div>
          <p className="mt-6 text-center text-xs leading-relaxed text-muted dark:text-white/48">
            Resumes are evaluated against evidence in the document. Scores support your decision, they do not replace it.
          </p>
        </div>
      </section>
    </div>
  );
}
