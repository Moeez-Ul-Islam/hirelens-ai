"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { useAuth } from "@/lib/auth";
import { Avatar, Spinner } from "./ui";

const NAV = [
  { href: "/", label: "Overview", icon: "M4 5a1 1 0 0 1 1-1h4v7H4zM13 4h6a1 1 0 0 1 1 1v4h-7zM4 15h5v5H5a1 1 0 0 1-1-1zM13 13h7v6a1 1 0 0 1-1 1h-6z" },
  { href: "/candidates", label: "Candidates", icon: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" },
  { href: "/upload", label: "Upload", icon: "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12" },
  { href: "/jobs", label: "Jobs", icon: "M20 7H4a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2zM16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2" },
  { href: "/settings", label: "Settings", icon: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" },
];

export function Logo({ compact = false, light = false }: { compact?: boolean; light?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-accent to-[#0a4f43] text-white shadow-lift" aria-hidden>
        <svg width="19" height="19" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.8-3.8M8.5 11l2 2 3.5-4" /></svg>
      </span>
      {!compact && (
        <span className={`text-[17px] font-semibold tracking-tight ${light ? "text-white" : "text-ink dark:text-white"}`}>
          HireLens <span className={light ? "text-teal-300" : "text-accent"}>AI</span>
        </span>
      )}
    </span>
  );
}

export function DarkToggle() {
  const [dark, setDark] = useState(false);
  useEffect(() => {
    const isDark = window.localStorage.getItem("hirelens_theme") === "dark";
    setDark(isDark);
    document.documentElement.classList.toggle("dark", isDark);
  }, []);
  const toggle = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    window.localStorage.setItem("hirelens_theme", next ? "dark" : "light");
  };
  return (
    <button type="button" onClick={toggle} aria-label={dark ? "Switch to light theme" : "Switch to dark theme"} aria-pressed={dark}
      className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full border border-line bg-white/70 text-muted transition hover:border-accent/40 hover:text-accent dark:border-white/15 dark:bg-white/5 dark:text-white/70 dark:hover:text-teal-300">
      {dark ? (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" aria-hidden><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></svg>
      ) : (
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" /></svg>
      )}
    </button>
  );
}

export default function Shell({ children }: { children: ReactNode }) {
  const { user, workspace, loading, signOut } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [menuOpen, setMenuOpen] = useState(false);

  useEffect(() => { if (!loading && !user) router.replace("/login"); }, [loading, user, router]);
  useEffect(() => { setMenuOpen(false); }, [pathname]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center gap-2">
        <Logo />
        <Spinner label="Loading your workspace" />
      </div>
    );
  }

  const workspaceName = workspace?.name || workspace?.company_name || "Your workspace";
  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));
  const logout = async () => { await signOut(); router.replace("/login"); };

  return (
    <div className="flex min-h-screen flex-col text-ink dark:text-white">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-accent focus:px-4 focus:py-2 focus:text-white">Skip to content</a>
      <header className="sticky top-0 z-40 px-3 pt-3 sm:px-5">
        <div className="mx-auto flex min-h-[68px] w-full max-w-7xl items-center gap-3 rounded-2xl border border-white/60 bg-white/80 px-4 shadow-nav backdrop-blur-xl dark:border-white/10 dark:bg-[#0c1a17]/85 sm:px-5">
          <Link href="/" aria-label="HireLens AI home" className="shrink-0 rounded-xl"><Logo /></Link>

          <nav className="mx-auto hidden items-center gap-1 rounded-full border border-line/80 bg-mist/80 p-1 dark:border-white/10 dark:bg-white/[0.04] lg:flex" aria-label="Primary">
            {NAV.map((item) => (
              <Link key={item.href} href={item.href} aria-current={isActive(item.href) ? "page" : undefined}
                className={`inline-flex min-h-11 items-center gap-2 rounded-full px-4 text-sm font-medium transition duration-200 ${isActive(item.href) ? "bg-ink text-white shadow-soft dark:bg-white dark:text-ink" : "text-muted hover:bg-white hover:text-ink dark:text-white/65 dark:hover:bg-white/10 dark:hover:text-white"}`}>
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={item.icon} /></svg>
                {item.label}
              </Link>
            ))}
          </nav>

          <div className="ml-auto flex items-center gap-2.5 lg:ml-0">
            <div className="hidden items-center gap-2.5 pr-1 xl:flex" title={`${workspaceName} · ${user.email}`}>
              <Avatar name={user.name || user.email} size="sm" />
              <span className="max-w-[170px] leading-tight">
                <span className="block truncate text-[13px] font-semibold">{workspaceName}</span>
                <span className="block truncate text-xs text-muted dark:text-white/55">{user.name || user.email}</span>
              </span>
            </div>
            <Link href="/upload" className="hidden min-h-11 items-center gap-2 rounded-full bg-accent px-5 text-sm font-semibold text-white shadow-lift transition hover:-translate-y-px hover:bg-accent-dark sm:inline-flex">
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M12 5v14M5 12h14" /></svg>
              Upload resume
            </Link>
            <DarkToggle />
            <button type="button" onClick={() => void logout()} aria-label="Sign out" title="Sign out"
              className="hidden h-11 w-11 items-center justify-center rounded-full border border-line bg-white/70 text-muted transition hover:border-rose-200 hover:text-rose-600 dark:border-white/15 dark:bg-white/5 dark:text-white/70 dark:hover:text-rose-300 lg:flex">
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" /></svg>
            </button>
            <button type="button" onClick={() => setMenuOpen((v) => !v)} aria-expanded={menuOpen} aria-controls="mobile-nav" aria-label={menuOpen ? "Close menu" : "Open menu"}
              className="flex h-11 w-11 items-center justify-center rounded-full border border-line bg-white/70 text-ink transition hover:border-accent/40 dark:border-white/15 dark:bg-white/5 dark:text-white lg:hidden">
              <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" aria-hidden>
                {menuOpen ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 7h16M4 12h16M4 17h16" />}
              </svg>
            </button>
          </div>
        </div>

        {menuOpen && (
          <nav id="mobile-nav" aria-label="Primary mobile" className="mx-auto mt-2 w-full max-w-7xl animate-fade-up rounded-2xl border border-white/60 bg-white/95 p-3 shadow-nav backdrop-blur-xl dark:border-white/10 dark:bg-[#0c1a17]/95 lg:hidden">
            <div className="flex items-center gap-3 px-3 pb-3 pt-1">
              <Avatar name={user.name || user.email} />
              <div className="min-w-0">
                <p className="truncate text-sm font-semibold">{workspaceName}</p>
                <p className="truncate text-xs text-muted dark:text-white/55">{user.name ? `${user.name} · ` : ""}{user.email}</p>
              </div>
            </div>
            <div className="grid gap-1 sm:grid-cols-2">
              {NAV.map((item) => (
                <Link key={item.href} href={item.href} aria-current={isActive(item.href) ? "page" : undefined}
                  className={`flex min-h-11 items-center gap-3 rounded-xl px-3.5 text-sm font-medium transition ${isActive(item.href) ? "bg-ink text-white dark:bg-white dark:text-ink" : "text-muted hover:bg-mist hover:text-ink dark:text-white/70 dark:hover:bg-white/5 dark:hover:text-white"}`}>
                  <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={item.icon} /></svg>
                  {item.label === "Upload" ? "Upload resume" : item.label}
                </Link>
              ))}
              <button type="button" onClick={() => void logout()} className="flex min-h-11 items-center gap-3 rounded-xl px-3.5 text-left text-sm font-medium text-muted transition hover:bg-rose-50 hover:text-rose-600 dark:text-white/70 dark:hover:bg-rose-400/10 dark:hover:text-rose-300">
                <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9" /></svg>
                Sign out
              </button>
            </div>
          </nav>
        )}
      </header>

      <main id="main" className="mx-auto w-full max-w-7xl flex-1 animate-fade-up px-4 pb-14 pt-8 sm:px-6 sm:pt-10 lg:px-8">{children}</main>
      <footer className="mx-auto flex w-full max-w-7xl flex-wrap items-center justify-between gap-2 px-6 pb-8 text-xs text-muted dark:text-white/45 lg:px-8">
        <span>HireLens AI · Evidence based hiring decisions</span>
        <span className="truncate">{workspaceName}</span>
      </footer>
    </div>
  );
}
