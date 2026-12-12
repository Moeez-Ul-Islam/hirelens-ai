/** Normalize a score that may arrive as 0-1 or 0-100 into a 0-100 integer. */
export function normalizeScore(score: number | null | undefined): number | null {
  if (score === null || score === undefined || Number.isNaN(Number(score))) return null;
  const n = Number(score);
  const pct = n > 0 && n <= 1 ? n * 100 : n;
  return Math.max(0, Math.min(100, Math.round(pct)));
}

export function formatScore(score: number | null | undefined): string {
  const n = normalizeScore(score);
  return n === null ? "—" : `${n}%`;
}

export function scoreTone(score: number | null | undefined): "strong" | "good" | "fair" | "low" | "none" {
  const n = normalizeScore(score);
  if (n === null) return "none";
  if (n >= 80) return "strong";
  if (n >= 60) return "good";
  if (n >= 40) return "fair";
  return "low";
}

export function formatDate(value?: string | null): string {
  if (!value) return "—";
  const d = new Date(value);
  if (Number.isNaN(d.getTime())) return value;
  return d.toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
}

export function initials(name?: string | null): string {
  if (!name?.trim()) return "?";
  return name.trim().split(/\s+/).slice(0, 2).map((p) => p[0]?.toUpperCase()).join("");
}

export function parseSkillList(input: string): string[] {
  return input.split(/[,\n]/).map((s) => s.trim()).filter(Boolean);
}
