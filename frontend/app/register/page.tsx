"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import AuthLayout from "@/components/AuthLayout";
import { btnPrimary, inputCls, labelCls } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function RegisterPage() {
  const router = useRouter();
  const { signIn } = useAuth();
  const [name, setName] = useState("");
  const [companyName, setCompanyName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    if (password.length < 8) { setError("Please choose a password of at least 8 characters."); return; }
    setBusy(true);
    try {
      const data = await api.register({ email: email.trim(), password, name: name.trim(), company_name: companyName.trim() });
      signIn(data);
      router.replace("/");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Registration failed. Please try again.");
    } finally { setBusy(false); }
  };

  return (
    <AuthLayout title="Create your workspace" subtitle="Set up your hiring workspace and start evaluating resumes in minutes.">
      <form onSubmit={submit} className="space-y-4" noValidate>
        <div>
          <label htmlFor="name" className={labelCls}>Your name</label>
          <input id="name" required autoComplete="name" value={name} onChange={(e) => setName(e.target.value)} placeholder="Full name" className={inputCls} />
        </div>
        <div>
          <label htmlFor="company" className={labelCls}>Company name</label>
          <input id="company" required autoComplete="organization" value={companyName} onChange={(e) => setCompanyName(e.target.value)} placeholder="Company or team" className={inputCls} />
        </div>
        <div>
          <label htmlFor="email" className={labelCls}>Work email</label>
          <input id="email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" className={inputCls} />
        </div>
        <div>
          <label htmlFor="password" className={labelCls}>Password</label>
          <input id="password" type="password" required autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="At least 8 characters" className={inputCls} />
        </div>
        {error && <p role="alert" className="rounded-lg bg-rose-50 px-3.5 py-2.5 text-sm text-rose-700 ring-1 ring-inset ring-rose-200 dark:bg-rose-400/10 dark:text-rose-300 dark:ring-rose-400/25">{error}</p>}
        <button type="submit" disabled={busy} className={`${btnPrimary} w-full py-3`}>{busy ? "Creating workspace…" : "Create workspace"}</button>
      </form>
      <p className="mt-6 text-center text-sm text-muted dark:text-white/60">
        Already have an account?{" "}
        <Link href="/login" className="font-medium text-accent hover:underline">Sign in</Link>
      </p>
    </AuthLayout>
  );
}
