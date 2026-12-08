# syntax=docker/dockerfile:1
# Didebaan — Django API image (used by the web, worker and beat services)
# Build context: repository root.  docker build -t didebaan-api .

FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DJANGO_SETTINGS_MODULE=config.settings \
    HOME=/app

WORKDIR /app

# Install dependencies first so source edits reuse the cached layer.
# The vendored wheelhouse lets this layer build with no network access at all.
# Set --build-arg OFFLINE=0 to force an install from the package index (needed
# for non-x86_64 hosts or when refreshing pinned versions).
COPY backend/requirements.txt ./requirements.txt
COPY docker/offline/wheelhouse /opt/wheelhouse
ARG OFFLINE=auto
RUN set -eu; \
    if [ "$OFFLINE" != "0" ] && [ -n "$(ls -A /opt/wheelhouse 2>/dev/null)" ] && [ "$(uname -m)" = "x86_64" ]; then \
        echo "Installing Python dependencies from the vendored wheelhouse"; \
        pip install --no-index --find-links=/opt/wheelhouse -r requirements.txt; \
    else \
        echo "Installing Python dependencies from the package index"; \
        pip install --no-cache-dir -r requirements.txt; \
    fi

# Application source (the frontend is a separate image).
COPY backend/ ./

# Non-root runtime user. Logs, collected static and the beat schedule live in
# writable directories that Compose mounts as named volumes.
RUN addgroup --system aml \
    && adduser --system --ingroup aml --home /app --no-create-home aml \
    && mkdir -p /app/logs /app/staticfiles /app/beat \
    && chown -R aml:aml /app

COPY --chown=aml:aml docker/backend-entrypoint.sh /usr/local/bin/backend-entrypoint.sh
RUN chmod 0755 /usr/local/bin/backend-entrypoint.sh

USER aml

EXPOSE 8000

# The healthcheck lives on the `backend` service in docker-compose.yml, not here:
# this image also runs Celery worker/beat, which never listen on port 8000.

ENTRYPOINT ["backend-entrypoint.sh"]
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "3", "--timeout", "120", "--access-logfile", "-", "--error-logfile", "-"]
