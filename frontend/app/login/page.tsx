"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import AuthLayout from "@/components/AuthLayout";
import { btnPrimary, inputCls, labelCls, SampleBadge } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function LoginPage() {
  const router = useRouter();
  const { user, loading, signIn } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => { if (!loading && user) router.replace("/"); }, [loading, user, router]);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError(""); setBusy(true);
    try {
      const data = await api.login({ email: email.trim(), password });
      signIn(data);
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed. Please try again.");
    } finally { setBusy(false); }
  };

  return (
    <AuthLayout title="Welcome back" subtitle="Sign in to review candidates and job matches.">
      <form onSubmit={submit} className="space-y-4" noValidate>
        <div>
          <label htmlFor="email" className={labelCls}>Work email</label>
          <input id="email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" className={inputCls} />
        </div>
        <div>
          <label htmlFor="password" className={labelCls}>Password</label>
          <input id="password" type="password" required autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Your password" className={inputCls} />
        </div>
        {error && <p role="alert" className="rounded-lg bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700 ring-1 ring-inset ring-rose-200 dark:bg-rose-400/10 dark:text-rose-300 dark:ring-rose-400/25">{error}</p>}
        <button type="submit" disabled={busy} className={`${btnPrimary} w-full py-3`}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>

      <div className="mt-6 rounded-xl border border-dashed border-line bg-mist px-4 py-3.5 dark:border-white/15 dark:bg-white/[0.03]">
        <div className="flex items-center gap-2">
          <p className="text-[13px] font-semibold text-ink dark:text-white">Demo account</p>
          <SampleBadge />
        </div>
        <p className="mt-1.5 text-[13px] leading-relaxed text-muted dark:text-white/60">
          Explore with sample data using <span className="font-medium text-ink dark:text-white">demo@hirelens.local</span> and password <span className="font-medium text-ink dark:text-white">DemoPass123!</span>
        </p>
        <button type="button" onClick={() => { setEmail("demo@hirelens.local"); setPassword("DemoPass123!"); }}
          className="mt-2.5 text-[13px] font-medium text-accent hover:underline">
          Fill demo credentials
        </button>
      </div>

      <p className="mt-6 text-center text-sm text-muted dark:text-white/60">
        New to HireLens?{" "}
        <Link href="/register" className="font-medium text-accent hover:underline">Create a workspace</Link>
      </p>
    </AuthLayout>
  );
}
