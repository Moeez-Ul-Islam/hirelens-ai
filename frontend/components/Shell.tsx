"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { useAuth } from "@/lib/auth";
import { Avatar, Spinner } from "./ui";

const NAV = [
  { href: "/", label: "Overview", icon: "M4 5a1 1 0 0 1 1-1h4v7H4zM13 4h6a1 1 0 0 1 1 1v4h-7zM4 15h5v5H5a1 1 0 0 1-1-1zM13 13h7v6a1 1 0 0 1-1 1h-6z" },
  { href: "/candidates", label: "Candidates", icon: "M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75" },
  { href: "/upload", label: "Upload resume", icon: "M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12" },
  { href: "/jobs", label: "Jobs", icon: "M20 7H4a2 2 0 0 0-2 2v10a2 2 0 0 0 2 2h16a2 2 0 0 0 2-2V9a2 2 0 0 0-2-2zM16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2" },
  { href: "/settings", label: "Settings", icon: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" },
];

export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2.5">
      <span className="flex h-9 w-9 items-center justify-center rounded-[10px] bg-accent text-white" aria-hidden>
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"><circle cx="11" cy="11" r="7" /><path d="m20 20-3.8-3.8M8.5 11l2 2 3.5-4" /></svg>
      </span>
      {!compact && (
        <span className="text-[17px] font-semibold tracking-tight text-ink dark:text-white">
          HireLens <span className="text-accent">AI</span>
        </span>
      )}
    </span>
  );
}

function DarkToggle() {
  const [dark, setDark] = useState(false);
  useEffect(() => {
    const saved = window.localStorage.getItem("hirelens_theme");
    const isDark = saved === "dark";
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
    <button onClick={toggle} aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
      className="flex h-9 w-9 items-center justify-center rounded-lg border border-line text-muted transition hover:border-accent/40 hover:text-accent dark:border-white/15 dark:text-white/70">
      {dark ? (
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden><circle cx="12" cy="12" r="4" /><path d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" /></svg>
      ) : (
        <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" aria-hidden><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z" /></svg>
      )}
    </button>
  );
}

export default function Shell({ children }: { children: ReactNode }) {
  const { user, workspace, loading, signOut } = useAuth();
  const pathname = usePathname();
  const router = useRouter();

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-mist dark:bg-[#0b1514]">
        <Spinner label="Loading your workspace" />
      </div>
    );
  }

  const workspaceName = workspace?.name || workspace?.company_name || "Your workspace";
  const isActive = (href: string) => (href === "/" ? pathname === "/" : pathname.startsWith(href));

  return (
    <div className="min-h-screen bg-mist text-ink dark:bg-[#0b1514] dark:text-white">
      <aside className="fixed inset-y-0 left-0 z-20 hidden w-64 flex-col border-r border-line bg-white px-5 py-6 dark:border-white/10 dark:bg-[#0e1a18] lg:flex">
        <Link href="/" aria-label="HireLens AI home"><Logo /></Link>
        <p className="mt-7 truncate px-2 text-xs font-medium uppercase tracking-wider text-muted dark:text-white/45">{workspaceName}</p>
        <nav className="mt-2 space-y-1" aria-label="Primary">
          {NAV.map((item) => (
            <Link key={item.href} href={item.href} aria-current={isActive(item.href) ? "page" : undefined}
              className={`flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition ${isActive(item.href) ? "bg-accent-faint text-accent dark:bg-accent/15" : "text-muted hover:bg-mist hover:text-ink dark:text-white/65 dark:hover:bg-white/5 dark:hover:text-white"}`}>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden><path d={item.icon} /></svg>
              {item.label}
            </Link>
          ))}
        </nav>
        <div className="mt-auto border-t border-line pt-5 dark:border-white/10">
          <div className="flex items-center gap-3 px-2">
            <Avatar name={user.name || user.email} size="sm" />
            <div className="min-w-0">
              <p className="truncate text-sm font-medium">{user.name || user.email}</p>
              <p className="truncate text-xs text-muted dark:text-white/50">{user.email}</p>
            </div>
          </div>
          <button onClick={() => { signOut(); router.replace("/login"); }}
            className="mt-4 w-full rounded-lg px-3 py-2 text-left text-sm font-medium text-muted transition hover:bg-mist hover:text-ink dark:text-white/65 dark:hover:bg-white/5 dark:hover:text-white">
            Sign out
          </button>
        </div>
      </aside>

      <div className="lg:pl-64">
        <header className="sticky top-0 z-10 flex items-center justify-between gap-4 border-b border-line bg-white/85 px-5 py-3.5 backdrop-blur dark:border-white/10 dark:bg-[#0b1514]/85 sm:px-8">
          <div className="lg:hidden"><Logo /></div>
          <p className="hidden truncate text-sm text-muted dark:text-white/55 lg:block">{workspaceName}</p>
          <div className="flex items-center gap-3">
            <Link href="/upload" className="hidden rounded-lg bg-accent px-4 py-2 text-sm font-medium text-white transition hover:bg-accent-dark sm:inline-flex">
              Upload resume
            </Link>
            <DarkToggle />
            <button onClick={() => { signOut(); router.replace("/login"); }} className="text-sm font-medium text-muted hover:text-accent dark:text-white/65 lg:hidden">
              Sign out
            </button>
          </div>
        </header>
        <nav className="flex gap-1 overflow-x-auto border-b border-line bg-white px-4 py-2 dark:border-white/10 dark:bg-[#0e1a18] lg:hidden" aria-label="Primary mobile">
          {NAV.map((item) => (
            <Link key={item.href} href={item.href}
              className={`whitespace-nowrap rounded-lg px-3 py-2 text-sm font-medium ${isActive(item.href) ? "bg-accent-faint text-accent dark:bg-accent/15" : "text-muted dark:text-white/65"}`}>
              {item.label}
            </Link>
          ))}
        </nav>
        <main className="mx-auto w-full max-w-6xl px-5 py-9 sm:px-8 sm:py-11">{children}</main>
      </div>
    </div>
  );
}
