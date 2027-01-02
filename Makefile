.DEFAULT_GOAL := help
.PHONY: help env demo drill up shoppers refresh truth report walk down destroy \
	install check lint types test test-database pixel theme browser versions docs format mutate audit schema

# A global PYTHONPATH, such as the one a sourced ROS 2 setup sets, would put its packages ahead
# of the virtual environment's.
unexport PYTHONPATH

# From 32768 on, Linux gives the ports to outgoing connections, and one of those could be there first.
export TEST_POSTGRES_PORT ?= 18438
export TEST_DATABASE_URL ?= postgresql://postgres:test@127.0.0.1:$(TEST_POSTGRES_PORT)/postgres

help:
	@echo "To see it"
	@echo "  demo           build and start everything, let 23 weeks of customers in, count them,"
	@echo "                 and hold the result against what really happened"
	@echo "  drill          the same, but killed twice in the middle: is anything lost, or counted twice? (after demo)"
	@echo "  report         write baseline, audit and A/B tests into out/, as the client gets them"
	@echo "  walk           go through the shop in a browser again, and write down what the audit is about"
	@echo "  refresh        read new orders, and put new hits together to visits"
	@echo "  down           stop everything and keep the data"
	@echo "  up             start it again"
	@echo "  destroy        stop everything and delete the data"
	@echo ""
	@echo "To change it"
	@echo "  install        install the dependencies from the lock files"
	@echo "  check          format, lint, import rules, types, tests, coverage, pixel, theme"
	@echo "  browser        buy a print in a real browser and look for it on the desk (after demo)"
	@echo "  versions       photograph both versions of every A/B test, for its plan (after demo)"
	@echo "  docs           take the pictures of the README, and print the three reports (after demo)"
	@echo "  format         format and auto-fix lint findings"
	@echo "  mutate         break the core on purpose, line by line, and see if a test notices"
	@echo "  audit          look for known vulnerabilities in the dependencies"
	@echo "  schema         write down again what Shopify's schema and our contract say"

env: .env

secret = $$(head -c 24 /dev/urandom | od -An -vtx1 | tr -d ' \n')

.env:
	@umask 077 && printf '%s\n' \
		"POSTGRES_PASSWORD=$(secret)" \
		"CROLAB_DATABASE_PASSWORD=$(secret)" \
		"CROLAB_DESK_PASSWORD=$(secret)" \
		"SHOPIFY_CLIENT_ID=desk" \
		"SHOPIFY_CLIENT_SECRET=shpss_$(secret)" > .env
	@echo "wrote .env with new passwords"

# Both can have another port in .env.
SHOP = http://localhost:$$(docker compose port shop 8940 | cut -d: -f2)
DESK = http://localhost:$$(docker compose port desk 8941 | cut -d: -f2)

demo: up shoppers refresh truth
	@echo ""
	@echo "The shop:      $(SHOP)"
	@echo "The baseline:  $(DESK)"
	@echo "The audit:     $(DESK)/audit"
	@echo "The A/B tests: $(DESK)/tests"
	@echo "Live hits:     $(DESK)/live"

drill: .env
	@scripts/drill.sh

up: .env
	docker compose up --build --detach --wait

shoppers refresh truth: .env
	docker compose --progress quiet run --rm $@

report: .env
	@mkdir -p out
	docker compose --progress quiet run --rm --no-TTY report > out/.report
	@mv out/.report out/hangwell-baseline.html
	docker compose --progress quiet run --rm --no-TTY report audit > out/.report
	@mv out/.report out/hangwell-audit.html
	docker compose --progress quiet run --rm --no-TTY report tests > out/.report
	@mv out/.report out/hangwell-tests.html
	@echo "wrote hangwell-baseline.html, hangwell-audit.html and hangwell-tests.html into out/"

# The stand-in shows the code to sign in with on its page, where a real shop sends it. And it is
# ours, so it does not matter whether the browser finds a sandbox. Its audit was made in August, in
# the calendar of its customers.
walk: node_modules
	@test -n "$$CHROMIUM" || uv run playwright install chromium
	uv run python -m walk "$(SHOP)" audit \
		--axe node_modules/axe-core/axe.min.js --email audit@example.com --code-at ".note strong" \
		--on 2026-08-26 --no-sandbox

down:
	docker compose down

destroy:
	docker compose down --volumes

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
	@git ls-files 'src/*.py' 'walk/*' 'lab/*.py' | xargs wc -l \
		| awk '$$2 != "total" && $$1 > 500 {print $$2, $$1, "lines"; long = 1} END {exit long}'

types: node_modules
	uv run mypy
	npx tsc --project walk

# Some tests ask Node: is the contract the same in pixel/, and are the invented hits like real ones?
test: test-database node_modules
	uv run coverage run -m pytest
	uv run coverage report

test-database:
	@docker compose --file compose.test.yaml up --detach --wait --quiet-pull

pixel: node_modules
	npx tsc --project pixel
	node --test pixel/pixel.test.js

theme: node_modules
	node scripts/check-theme.js

# With CHROMIUM=/usr/bin/chromium it takes that browser instead of downloading one.
browser: node_modules
	@test -n "$$CHROMIUM" || uv run playwright install chromium
	SHOP_URL=$(SHOP) DESK_URL=$(DESK) uv run pytest -m browser tests/browser

versions: node_modules
	@test -n "$$CHROMIUM" || uv run playwright install chromium
	SHOP_URL=$(SHOP) uv run python -m scripts.versions

docs: report
	@test -n "$$CHROMIUM" || uv run playwright install chromium
	SHOP_URL=$(SHOP) DESK_URL=$(DESK) uv run python -m scripts.docs

format:
	uv run ruff format .
	uv run ruff check --fix .

# What an earlier run has left in its folder would be counted instead of what is there now.
mutate:
	@rm -rf mutants
	uv run --group mutation mutmut run
	uv run --group mutation mutmut export-cicd-stats
	@uv run python -c "import json; s = json.load(open('mutants/mutmut-cicd-stats.json')); \
		n = s['killed'] / s['total']; print(f'{n:.0%} of {s[\"total\"]} mutants killed'); \
		raise SystemExit(n < 0.97)"

audit:
	uv export --quiet --locked --no-default-groups --no-emit-project --output-file .audit.txt
	uvx pip-audit==2.10.1 --disable-pip --require-hashes --requirement .audit.txt
	npm audit

schema:
	uv run python scripts/shopify_schema.py
	uv run python -m scripts.hit_type
