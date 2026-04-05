# syntax=docker/dockerfile:1
# Phase 5 Plan 05: dashboard multi-stage image
# Stage 1 compiles the Vite SPA with Node 22. Stage 2 serves the static dist/
# output from a non-root nginx:alpine on port 8080 (8080 because non-root cannot
# bind <1024; see 05-RESEARCH.md Pattern 14 and Open Question 5).

# ---------- Stage 1: Vite production build ----------
FROM node:22-slim AS builder

WORKDIR /app

# Install deps first (layer cache) — package-lock.json is checked in by 05-03
COPY package.json package-lock.json* ./
RUN npm ci

# Copy build inputs. tests/ is included so tsc -b in `npm run build` can
# type-check test files alongside src (dashboard's build script runs tsc -b).
COPY tsconfig.json tsconfig.node.json vite.config.ts index.html ./
COPY src ./src
COPY tests ./tests

RUN npm run build
# Output: /app/dist

# ---------- Stage 2: nginx:alpine runtime (non-root) ----------
FROM nginx:alpine AS runtime

# Copy the built SPA
COPY --from=builder /app/dist /usr/share/nginx/html

# Drop in our server block (listens on 8080, SPA fallback, /healthz probe)
COPY nginx.conf /etc/nginx/conf.d/default.conf

# nginx:alpine ships with a non-root `nginx` user (uid 101). Grant it ownership
# of the dirs it needs to write to at runtime, flip the main server listen
# directive to 8080 (defensive — our conf.d already listens on 8080), and strip
# the top-level `user nginx;` directive which requires root to drop privileges.
RUN chown -R nginx:nginx /var/cache/nginx /var/run /var/log/nginx /usr/share/nginx/html \
    && sed -i 's,listen.*80;,listen 8080;,' /etc/nginx/conf.d/default.conf \
    && sed -i '/user[[:space:]]*nginx/d' /etc/nginx/nginx.conf

USER nginx
EXPOSE 8080

CMD ["nginx", "-g", "daemon off;"]
