export type User = { id?: number | string; email: string; name?: string; [k: string]: unknown };
export type Workspace = { id?: number | string; name?: string; company_name?: string; [k: string]: unknown };
export type AuthResponse = { token: string; user: User; workspace: Workspace; role?: string };

export type KeyQuality = { quality: string; evidence?: string };
export type EvaluationProfile = {
  skills?: string[];
  experience_years?: number | string | null;
  education?: string | string[] | null;
  projects?: (string | { name?: string; title?: string; description?: string })[];
  [k: string]: unknown;
};
export type Evaluation = {
  id?: number | string;
  key_qualities?: KeyQuality[];
  strengths?: string[];
  gaps?: string[];
  risks?: string[];
  interview_questions?: string[];
  method?: string;
  profile?: EvaluationProfile;
  created_at?: string;
  [k: string]: unknown;
};

export type Match = {
  id?: number | string;
  candidate_id?: number | string;
  candidate?: number | string | { id: number | string; name?: string; email?: string; is_sample?: boolean };
  candidate_name?: string;
  job_id?: number | string;
  job?: number | string | { id: number | string; title?: string };
  job_title?: string;
  score: number;
  breakdown?: Record<string, number | string> | { label?: string; name?: string; score?: number; weight?: number }[];
  matched?: string[];
  partial?: string[];
  missing?: string[];
  key_qualities?: KeyQuality[];
  created_at?: string;
  [k: string]: unknown;
};

export type Resume = {
  id?: number | string;
  file?: string; file_url?: string; url?: string; filename?: string; original_filename?: string;
  extracted_text?: string; text?: string;
  [k: string]: unknown;
};

export type Candidate = {
  id: number | string;
  name: string;
  email?: string | null;
  phone?: string | null;
  headline?: string | null;
  status: string;
  source?: string | null;
  is_sample?: boolean;
  created_at?: string;
  resume?: Resume | null;
  latest_evaluation?: Evaluation | null;
  matches?: Match[];
  [k: string]: unknown;
};

export type Job = {
  id: number | string;
  title: string;
  description?: string;
  must_have_skills?: string[];
  preferred_skills?: string[];
  min_experience_years?: number | string | null;
  education?: string | null;
  created_at?: string;
  matches?: Match[];
  [k: string]: unknown;
};

export type DashboardStats = {
  total_candidates: number;
  evaluated: number;
  shortlisted: number;
  jobs: number;
  avg_match_score: number | null;
  recent_candidates: Candidate[];
  pipeline: Record<string, number>;
};

export type UploadResult = {
  duplicate: boolean;
  queued: boolean;
  evaluation_request_id?: number;
  candidate: Candidate;
  evaluation?: Evaluation | null;
  match?: Match | null;
};

export type Settings = {
  workspace: Workspace;
  inbound_email_address?: string | null;
  webhook_url?: string | null;
  email_connected: boolean;
  [k: string]: unknown;
};

export const CANDIDATE_STATUSES = [
  "new", "screening", "shortlisted", "interview", "offer", "hired", "rejected",
] as const;

export function statusLabel(s?: string | null): string {
  if (!s) return "New";
  return s.replace(/[_-]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}
