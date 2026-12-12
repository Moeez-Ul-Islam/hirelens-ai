# HireLens AI frontend — Next.js (multi-stage, node:24-alpine).
#
#   docker build -t hirelens-frontend \
#     --build-arg NEXT_PUBLIC_API_URL=https://api.example.com ./frontend
#
# NEXT_PUBLIC_API_URL is inlined into the browser bundle at BUILD time, so it
# must be the URL the user's browser will use to reach the Django API — not a
# container-internal hostname. Rebuild the image when it changes.
#
# Note: this image runs `next start` with the full node_modules tree, which
# works without any next.config changes. If `output: "standalone"` is later
# enabled in next.config, the runner stage can be slimmed down to copy
# .next/standalone + .next/static + public and run `node server.js`.

# ---- Dependencies -----------------------------------------------------------
FROM node:24-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

# ---- Build ------------------------------------------------------------------
FROM node:24-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .

ARG NEXT_PUBLIC_API_URL=http://localhost:8000
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL} \
    NEXT_TELEMETRY_DISABLED=1

RUN mkdir -p public \
    && npm run build

# ---- Runtime ----------------------------------------------------------------
FROM node:24-alpine AS runner
WORKDIR /app

ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000

# Full node_modules from the deps stage. (`next start` loads next.config.ts
# at runtime, which needs the TypeScript toolchain, so a production-only
# install is not safe here unless the config is converted to .mjs/.js.)
COPY package.json package-lock.json ./
COPY --from=deps /app/node_modules ./node_modules

COPY --from=builder /app/.next ./.next
COPY --from=builder /app/public ./public
# next.config.* is read at runtime by `next start`; copy whichever exists.
COPY --from=builder /app/next.config.* ./

# Run as the built-in non-root `node` user.
RUN chown -R node:node /app
USER node

EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=40s --retries=3 \
    CMD node -e "fetch('http://127.0.0.1:'+(process.env.PORT||3000)+'/').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))"

CMD ["sh", "-c", "exec npm run start -- -H 0.0.0.0 -p ${PORT:-3000}"]
