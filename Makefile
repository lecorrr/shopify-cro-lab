.DEFAULT_GOAL := help
.PHONY: help install check lint types test test-database pixel theme format mutate audit schema

# A global PYTHONPATH, such as the one a sourced ROS 2 setup sets, would put its packages ahead
# of the virtual environment's.
unexport PYTHONPATH

export TEST_POSTGRES_PORT ?= 55438
export TEST_DATABASE_URL ?= postgresql://postgres:test@127.0.0.1:$(TEST_POSTGRES_PORT)/postgres

help:
	@echo "To change it"
	@echo "  install        install the dependencies from the lock files"
	@echo "  check          format, lint, import rules, types, tests, coverage, pixel, theme"
	@echo "  format         format and auto-fix lint findings"
	@echo "  mutate         break the core on purpose, line by line, and see if a test notices"
	@echo "  audit          look for known vulnerabilities in the dependencies"
	@echo "  schema         write down again what Shopify's schema and our contract say"

install: node_modules
	uv sync --locked

node_modules: package-lock.json
	npm ci --no-audit --no-fund
	@touch node_modules

check: lint types test pixel theme

lint:
	uv run ruff format --check .
	uv run ruff check .
	uv run lint-imports
	@git ls-files 'src/*.py' 'lab/*.py' | xargs wc -l \
		| awk '$$2 != "total" && $$1 > 500 {print $$2, $$1, "lines"; long = 1} END {exit long}'

types:
	uv run mypy

test: test-database
	uv run coverage run -m pytest
	uv run coverage report

test-database:
	@docker compose --file compose.test.yaml up --detach --wait --quiet-pull

pixel: node_modules
	npx tsc --project pixel
	node --test pixel/pixel.test.js

theme: node_modules
	node scripts/check-theme.js

format:
	uv run ruff format .
	uv run ruff check --fix .

mutate:
	uv run --group mutation mutmut run
	uv run --group mutation mutmut export-cicd-stats
	@uv run python -c "import json; s = json.load(open('mutants/mutmut-cicd-stats.json')); \
		n = s['killed'] / s['total']; print(f'{n:.0%} of {s[\"total\"]} mutants killed'); \
		raise SystemExit(n < 0.95)"

audit:
	uv export --quiet --locked --no-default-groups --no-emit-project --output-file .audit.txt
	uvx pip-audit==2.10.1 --disable-pip --require-hashes --requirement .audit.txt
	npm audit

schema:
	uv run python scripts/shopify_schema.py
	uv run python -m scripts.hit_type
