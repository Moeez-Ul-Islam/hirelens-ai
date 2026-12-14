# HireLens AI — Frontend

Next.js (App Router) + React + TypeScript + Tailwind CSS dashboard for HireLens AI.
Bright, minimalist, teal-accent design with an optional dark theme toggle (class strategy).

## Run

```bash
npm install
cp .env.example .env.local   # set NEXT_PUBLIC_API_URL if the API is not on localhost:8000
npm run dev                  # http://localhost:3000
```

Scripts: `dev`, `build`, `start`, `lint`, `typecheck`, `test` (vitest unit tests for score formatting).

## API contract

Base URL comes from `NEXT_PUBLIC_API_URL` (default `http://localhost:8000`).
Auth token is stored in `sessionStorage` (tab session only; user/workspace state is kept in memory, never persisted) and sent as `Authorization: Token <token>`.

- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`
- `GET /api/dashboard/stats`
- `GET/POST /api/candidates/…` (list accepts a bare array or `{results: []}`), upload, detail, status PATCH, evaluate
- `GET/POST /api/jobs/`, job detail, `POST /api/jobs/{id}/match/{candidate_id}/`
- `GET /api/settings/`

Demo login (sample data): `demo@hirelens.local` / `DemoPass123!`, available only
after seeding the demo user locally. The login page shows the demo account box
only when `NEXT_PUBLIC_DEMO_MODE=true` and `NEXT_PUBLIC_DEMO_EMAIL` /
`NEXT_PUBLIC_DEMO_PASSWORD` are set locally; leave all three unset in
production so no demo credentials ship in the bundle.

## Routes

`/` overview · `/login` · `/register` · `/candidates` · `/candidates/[id]` · `/upload` · `/jobs` · `/jobs/[id]` · `/settings`
