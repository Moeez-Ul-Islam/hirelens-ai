# HireLens AI — Backend

Django + DRF production v1. Token auth, workspace isolation, private resume
storage, deterministic scoring, Groq evaluation with local fallback, Celery
with eager fallback, inbound-email webhook.

## Run locally

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env   # edit values; DATABASE_URL optional (SQLite fallback)
.venv/bin/python manage.py migrate
.venv/bin/python manage.py seed_demo
.venv/bin/python manage.py runserver
```

Demo login after seeding: `demo@hirelens.local` / `DemoPass123!`
(sample candidates/jobs are flagged `is_sample=True`).

Celery worker (only needed when `REDIS_URL` is set and eager mode is off):

```bash
.venv/bin/celery -A config worker -l info
```

## Environment

See `.env.example`: `DATABASE_URL` (Postgres; SQLite fallback when unset),
`REDIS_URL`, `CELERY_TASK_ALWAYS_EAGER`, `GROQ_API_KEY`, `GROQ_MODEL`,
`INBOUND_EMAIL_SECRET`, `CORS_ALLOWED_ORIGINS` (default localhost:3000),
`MEDIA_ROOT` (private resume storage, served only via authenticated download).

## API (all under `/api/`, token auth: `Authorization: Token <token>`)

- `GET health`
- `POST auth/register` `{email, password, name, company_name}` → token + workspace (auto-created, caller is owner)
- `POST auth/login`, `GET auth/me`
- `GET/POST candidates/`, `GET/PATCH/DELETE candidates/{id}/`
  (`?search=&status=&source=&ordering=`; PATCH `status` to shortlist/reject/etc.)
- `POST candidates/upload` multipart `file` (PDF/DOCX, max 10MB, magic-byte checked),
  optional `job_id` to also match; duplicate file hash returns the existing candidate
- `POST candidates/{id}/evaluate`
- `GET candidates/{id}/resume/download` (authenticated, workspace-checked)
- `GET/POST jobs/`, `GET/PATCH/DELETE jobs/{id}/`
- `POST jobs/{id}/match/{candidate_id}`, `GET jobs/{id}/matches/`
- `GET dashboard/stats`, `GET settings` (workspace + inbound address placeholder, no secrets)
- `POST inbound/email` webhook, header `X-HireLens-Secret: <INBOUND_EMAIL_SECRET>`,
  JSON `{workspace_slug|workspace_id, message_id, from_email, subject, body_text,
  attachments:[{filename, content_base64}]}` — duplicate `message_id`/file hash detected

Optional header `X-Workspace-Id: <id-or-slug>` selects among the caller's
workspaces; every queryset is workspace-scoped.

## Evaluation & scoring

- Resume parsing: PDF via pypdf, DOCX via python-docx. Text too short →
  `parse_status=needs_ocr` (no OCR run, nothing invented).
- Evaluation: Groq OpenAI-compatible API when `GROQ_API_KEY` is set (resume
  delimited as untrusted data, injection-like lines stripped, strict JSON
  validation). Any failure → deterministic `local_fallback` with key
  qualities + evidence, strengths, gaps, risks, interview questions.
- Match score /100, deterministic: must-have skills 45, preferred 15,
  experience 20, education 10, projects/keywords 10. Related skills (synonym
  groups) earn half credit. Full breakdown returned.

## Tests

```bash
.venv/bin/python manage.py test
```
