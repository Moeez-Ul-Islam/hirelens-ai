"use client";
import { useCallback, useEffect, useState } from "react";
import Shell from "@/components/Shell";
import { Avatar, Card, ErrorState, PageHeader, Spinner } from "@/components/ui";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Settings } from "@/lib/types";

function CopyField({ label, value, hint }: { label: string; value?: string | null; hint?: string }) {
  const [copied, setCopied] = useState(false);
  const copy = async () => {
    if (!value) return;
    try {
      await navigator.clipboard.writeText(value);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2000);
    } catch { setCopied(false); }
  };
  return (
    <div>
      <p className="mb-1.5 text-[13px] font-medium">{label}</p>
      <div className="flex flex-wrap items-center gap-2">
        <code className="min-w-0 flex-1 truncate rounded-xl border border-line bg-mist px-3.5 py-2.5 text-[13px] dark:border-white/10 dark:bg-white/[0.04]">
          {value || "Not configured yet"}
        </code>
        <button onClick={() => void copy()} disabled={!value}
          className="min-h-11 rounded-full border border-line bg-white px-4 py-2.5 text-sm font-semibold transition hover:border-accent/40 hover:text-accent disabled:opacity-50 dark:border-white/15 dark:bg-white/[0.04]">
          {copied ? "Copied" : "Copy"}
        </button>
      </div>
      {hint && <p className="mt-1.5 text-xs leading-relaxed text-muted dark:text-white/50">{hint}</p>}
    </div>
  );
}

export default function SettingsPage() {
  const { user, workspace, role } = useAuth();
  const [settings, setSettings] = useState<Settings | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try { setSettings(await api.settings()); }
    catch (e) { setError(e instanceof Error ? e.message : "Could not load settings."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { void load(); }, [load]);

  const ws = settings?.workspace || workspace;
  const workspaceName = ws?.name || ws?.company_name || "Your workspace";

  return (
    <Shell>
      <PageHeader eyebrow="Workspace" title="Settings" subtitle="Your workspace details and the ways candidate resumes can reach HireLens." />
      {loading && <Spinner label="Loading settings" />}
      {!loading && error && <ErrorState message={error} onRetry={() => void load()} />}
      {!loading && !error && settings && (
        <div className="space-y-6">
          <Card className="px-6 py-6 sm:px-8">
            <h2 className="text-base font-semibold">Workspace</h2>
            <div className="mt-5 flex flex-wrap items-center gap-4">
              <Avatar name={workspaceName} size="lg" />
              <div>
                <p className="text-lg font-semibold">{workspaceName}</p>
                <p className="mt-0.5 text-sm text-muted dark:text-white/60">
                  {user?.name ? `${user.name} · ` : ""}{user?.email}{role ? ` · ${role}` : ""}
                </p>
              </div>
            </div>
            <dl className="mt-6 grid gap-4 border-t border-line pt-5 text-sm dark:border-white/10 sm:grid-cols-3">
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wider text-muted dark:text-white/45">Workspace</dt>
                <dd className="mt-1">{workspaceName}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wider text-muted dark:text-white/45">Signed in as</dt>
                <dd className="mt-1">{user?.email || "—"}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold uppercase tracking-wider text-muted dark:text-white/45">Email ingestion</dt>
                <dd className="mt-1">{settings.email_connected ? "Connected" : "Forwarding address ready"}</dd>
              </div>
            </dl>
          </Card>

          <Card className="px-6 py-6 sm:px-8">
            <h2 className="text-base font-semibold">Collect resumes by email</h2>
            <p className="mt-2 max-w-3xl text-sm leading-relaxed text-muted dark:text-white/65">
              Every workspace gets its own inbound email address. When a candidate resume arrives there as a PDF or DOCX
              attachment, HireLens adds the candidate to your pipeline and evaluates the resume automatically. No manual
              upload is needed.
            </p>
            <div className="mt-6 space-y-5">
              <CopyField
                label="Your inbound email address"
                value={settings.inbound_email_address}
                hint="Share this address with candidates, or forward applications to it from your hiring inbox."
              />
              <CopyField
                label="Forwarding webhook URL"
                value={settings.webhook_url}
                hint="For mail providers and automation tools that forward messages by webhook instead of email. Point the forwarding rule at this URL and attachments will be processed the same way."
              />
            </div>

            <div className="mt-7 rounded-xl bg-mist px-5 py-5 dark:bg-white/[0.04]">
              <h3 className="text-sm font-semibold">How forwarding works</h3>
              <ol className="mt-3 space-y-3 text-sm leading-relaxed text-muted dark:text-white/65">
                {[
                  "In your email provider, create a forwarding rule for your hiring inbox, for example applications@yourcompany.com.",
                  "Forward matching mail to your HireLens inbound address above. If your provider supports webhook forwarding, use the webhook URL instead.",
                  "Keep the resume attached as a PDF or DOCX. The candidate name and contact details are read from the document and the message.",
                  "New candidates appear on the Candidates page with source set to email, already evaluated and ready to match against a job.",
                ].map((step, i) => (
                  <li key={i} className="flex gap-3">
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-white text-xs font-semibold text-accent shadow-soft dark:bg-white/10">{i + 1}</span>
                    <span>{step}</span>
                  </li>
                ))}
              </ol>
            </div>
          </Card>

          <Card className="px-6 py-6 sm:px-8">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="max-w-2xl">
                <h2 className="text-base font-semibold">Gmail connection</h2>
                <p className="mt-2 text-sm leading-relaxed text-muted dark:text-white/65">
                  Direct Gmail connection is coming later. It will let HireLens watch a chosen label in your inbox without a
                  forwarding rule. Until then, the inbound address and webhook above cover email collection, and manual
                  upload always works.
                </p>
              </div>
              <span className="inline-flex items-center rounded-full bg-mist px-3 py-1.5 text-xs font-medium text-muted ring-1 ring-inset ring-line dark:bg-white/5 dark:text-white/60 dark:ring-white/10">
                {settings.email_connected ? "Connected" : "Coming later"}
              </span>
            </div>
          </Card>
        </div>
      )}
    </Shell>
  );
}
