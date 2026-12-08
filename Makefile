# Didebaan AML — Django best-practice run targets
# Usage: make run | make migrate | make test | make prod-run

PYTHON ?= python3
MANAGE = cd backend && $(PYTHON) manage.py
VENV = backend/venv
VENV_BIN = $(VENV)/bin

.PHONY: help venv install migrate run run-prod test shell createsuperuser collectstatic create-sample-rules check console demo docker-build docker-up docker-down docker-stop docker-restart docker-ps docker-logs docker-doctor docker-seed docker-admin docker-migrate docker-test docker-reset docker-offline-vendor docker-offline-build docker-offline-bundle docker-offline-load docker-offline-up docker-offline-verify

help:
	@echo "Didebaan AML — targets: venv, install, migrate, run, run-prod, test, shell, createsuperuser, collectstatic, create-sample-rules, console, demo"
	@echo "Docker — targets: docker-build, docker-up, docker-down, docker-stop, docker-restart, docker-ps, docker-logs SERVICE=..., docker-doctor, docker-seed, docker-admin, docker-migrate, docker-test, docker-reset"
	@echo "Offline — targets: docker-offline-vendor, docker-offline-build, docker-offline-bundle, docker-offline-load, docker-offline-up, docker-offline-verify"

venv:
	$(PYTHON) -m venv $(VENV)
	@echo "Activate with: source $(VENV_BIN)/activate"

install: venv
	$(VENV_BIN)/pip install -r backend/requirements.txt

migrate:
	$(MANAGE) migrate

run:
	$(MANAGE) runserver 0.0.0.0:8000

# Build the React console so Django serves it at /console/ (single origin).
console:
	npm --prefix frontend ci --offline --cache ./frontend/offline/npm-cache --no-audit --no-fund || \
		npm --prefix frontend ci --no-audit --no-fund
	npm --prefix frontend run build

# One command for a local demo: console + fictional data + demo role accounts.
demo: console
	$(MANAGE) seed_demo
	$(MANAGE) runserver 0.0.0.0:8000

run-prod:
	export DJANGO_ENV=production && $(MANAGE) runserver 0.0.0.0:8000

test:
	$(MANAGE) test

shell:
	$(MANAGE) shell

createsuperuser:
	$(MANAGE) createsuperuser

collectstatic:
	$(MANAGE) collectstatic --noinput

create-sample-rules:
	$(MANAGE) create_sample_rules

check:
	$(MANAGE) check

# Docker targets — full stack from docker-compose.yml
COMPOSE ?= docker compose

docker-build:
	$(COMPOSE) build

docker-up:
	$(COMPOSE) up -d --build

docker-down:
	$(COMPOSE) down

docker-stop:
	$(COMPOSE) stop

docker-restart:
	$(COMPOSE) restart

docker-ps:
	$(COMPOSE) ps

docker-logs:
	$(COMPOSE) logs -f $(SERVICE)

docker-seed:
	$(COMPOSE) --profile demo run --rm seed

docker-admin:
	$(COMPOSE) exec backend python manage.py createsuperuser

docker-migrate:
	$(COMPOSE) exec backend python manage.py migrate --noinput

docker-test:
	$(COMPOSE) run --rm -e RUN_MIGRATIONS=0 backend python manage.py test aml

docker-doctor:
	@$(COMPOSE) ps
	@echo "--- listeners on host ports 8080 / 8000 ---"
	@if command -v ss >/dev/null 2>&1; then ss -ltnp 2>/dev/null | grep -E ':(8080|8000)[[:space:]]' || echo "ports 8080 and 8000 look free"; else echo "ss not available; check ports manually"; fi
	@echo "--- resolved frontend port ---"
	@grep -E '^FRONTEND_PORT=' .env 2>/dev/null || echo "FRONTEND_PORT not set in .env (default 8080)"

docker-reset:
	$(COMPOSE) down -v

# Offline stack — builds and runs without any registry, PyPI or npm access.
# The vendored wheelhouse and npm cache are committed; the image bundle is not.
OFFLINE_COMPOSE = $(COMPOSE) -f docker-compose.yml -f docker-compose.offline.yml
OFFLINE_TAR ?= dist/didebaan-offline-images.tar

docker-offline-vendor:
	sh docker/offline/vendor.sh

docker-offline-build:
	OFFLINE=1 $(COMPOSE) build

docker-offline-bundle:
	sh docker/offline/bundle.sh dist

docker-offline-load:
	docker load -i $(OFFLINE_TAR)

docker-offline-up:
	$(OFFLINE_COMPOSE) up -d

docker-offline-verify:
	$(OFFLINE_COMPOSE) config -q
	@echo "offline compose configuration is valid"

# Iran market setup
setup-iran:
	$(MANAGE) migrate
	$(MANAGE) createsuperuser --noinput || true
	$(MANAGE) create_sample_rules
	@echo "Iranian market setup complete."

# Lint (Issue #38)
lint:
	cd backend && flake8 . --max-line-length=120 --exclude=migrations,venv,.git,__pycache__
