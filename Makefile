PYTHON ?= python3.12
VENV ?= .venv
PIP := $(VENV)/bin/pip
PY := $(VENV)/bin/python
UVICORN := $(VENV)/bin/uvicorn
PYTEST := $(VENV)/bin/pytest
RUFF := $(VENV)/bin/ruff
NPM ?= npm
DOCKER_COMPOSE ?= docker compose

export PYTHONPATH := backend:.

setup:
	@test -d $(VENV) || $(PYTHON) -m venv $(VENV)
	$(PIP) install --upgrade pip
	$(PIP) install -e .[dev]
	cd frontend && $(NPM) install
	@test -f .env || cp .env.example .env
	$(PY) scripts/generate_sample_data.py

infra-up:
	$(DOCKER_COMPOSE) up -d postgres redpanda redpanda-console localstack

infra-down:
	$(DOCKER_COMPOSE) down

db-migrate:
	PYTHONPATH=backend:. $(PY) -m alembic -c backend/alembic.ini upgrade head

seed:
	$(PY) -m event_guardian.cli seed

init-aws-local:
	$(PY) -m event_guardian.cli init-aws-local

dev:
	@echo "Run backend and frontend in separate terminals: make backend-dev / make frontend-dev"

backend-dev:
	PYTHONPATH=backend:. $(UVICORN) event_guardian.main:app --reload --host 127.0.0.1 --port 8000

frontend-dev:
	cd frontend && $(NPM) run dev -- --host 127.0.0.1 --port 5173

demo:
	$(PY) scripts/run_demo.py

send-good-events:
	$(PY) scripts/send_good_events.py

send-bad-events:
	$(PY) scripts/send_bad_events.py

test:
	PYTHONPATH=backend:. $(PYTEST) tests/backend -q

frontend-test:
	cd frontend && $(NPM) run test -- --run

test-all: test frontend-test

lint:
	$(RUFF) check backend tests scripts
	cd frontend && $(NPM) run lint

format:
	$(RUFF) format backend tests scripts
	cd frontend && $(NPM) run format

smoke-test:
	$(PY) scripts/smoke_test.py

generate-reports:
	$(PY) -m event_guardian.cli report generate --type quarantine-summary
	$(PY) -m event_guardian.cli report generate --type producer-quality
	$(PY) -m event_guardian.cli report generate --type validation-trend

aws-health:
	$(PY) -m event_guardian.cli aws inspect-health

chaos-pod-kill:
	bash scripts/chaos/pod_kill_mid_replay.sh

clean:
	rm -rf .venv .pytest_cache .ruff_cache htmlcov coverage backend/.coverage frontend/node_modules frontend/dist frontend/coverage reports/generated
