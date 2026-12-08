# syntax=docker/dockerfile:1
# Didebaan — React console image: build once with Node, serve with nginx.
# Build context: ./frontend
#
# The build stage uses node:20-slim (glibc) rather than alpine so the vendored
# npm cache — captured on a glibc x86_64 host — resolves the same optional
# native packages (rollup, esbuild) and the layer can build fully offline.

FROM node:20-slim AS build

WORKDIR /app

# Dependencies are restored from the vendored npm cache when it matches this
# platform. --build-arg OFFLINE=0 forces a normal registry install.
COPY package.json package-lock.json ./
COPY offline/npm-cache /opt/npm-cache
ARG OFFLINE=auto
RUN set -eu; \
    if [ "$OFFLINE" != "0" ] && [ -n "$(ls -A /opt/npm-cache 2>/dev/null)" ] && [ "$(uname -m)" = "x86_64" ]; then \
        echo "Installing Node dependencies from the vendored npm cache"; \
        npm ci --offline --cache /opt/npm-cache --no-audit --no-fund; \
    else \
        echo "Installing Node dependencies from the registry"; \
        npm ci --no-audit --no-fund; \
    fi

COPY . .

# Empty VITE_API_BASE keeps requests same-origin; nginx proxies /api to Django.
ARG VITE_API_BASE=""
ARG VITE_ENVIRONMENT=production
ENV VITE_API_BASE=${VITE_API_BASE} \
    VITE_ENVIRONMENT=${VITE_ENVIRONMENT}

RUN npm run build


FROM nginx:1.27-alpine AS runtime

RUN rm -f /etc/nginx/conf.d/default.conf
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html

EXPOSE 80

HEALTHCHECK --interval=15s --timeout=3s --start-period=10s --retries=5 \
    CMD wget -q -O /dev/null http://127.0.0.1/healthz || exit 1
