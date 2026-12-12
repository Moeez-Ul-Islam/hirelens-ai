"use client";
import type { ReactNode } from "react";
import { Logo } from "./Shell";
import { Card } from "./ui";

export default function AuthLayout({ title, subtitle, children }: { title: string; subtitle: string; children: ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-mist px-5 py-12 dark:bg-[#0b1514]">
      <Logo />
      <Card className="mt-8 w-full max-w-[440px] px-7 py-8 sm:px-9">
        <h1 className="text-2xl font-semibold tracking-tight text-ink dark:text-white">{title}</h1>
        <p className="mt-1.5 text-sm leading-relaxed text-muted dark:text-white/60">{subtitle}</p>
        <div className="mt-7">{children}</div>
      </Card>
      <p className="mt-6 max-w-sm text-center text-xs leading-relaxed text-muted dark:text-white/45">
        Resumes are evaluated against evidence in the document. Scores support your decision, they do not replace it.
      </p>
    </div>
  );
}
