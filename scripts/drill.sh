#!/usr/bin/env bash
# Cuts the power twice: while the hits of ten weeks arrive, and while the orders are read.
# Then everything is done again, and the count has to be right as if nothing had happened.
set -euo pipefail
cd "$(dirname "$0")/.."

compose() { docker compose --progress quiet "$@" < /dev/null; }
sql() { compose exec -T postgres psql --username postgres --dbname crolab --quiet --tuples-only --no-align --command "$1"; }

wait_for_rows() { # table, rows
  for _ in $(seq 600); do
    if (($(sql "SELECT count(*) FROM $1") >= $2)); then return; fi
    sleep 0.1
  done
  echo "there were never $2 rows in $1" >&2
  exit 1
}

echo "1. The desk forgets everything, and the customers come again."
compose up --detach --wait
sql "TRUNCATE hits, orders, orders_read"
sql "REFRESH MATERIALIZED VIEW visits"
compose run --rm --no-TTY shoppers > /dev/null 2>&1 &
shoppers=$!
wait_for_rows hits 50000

echo "2. The power goes: the database and the desk are killed."
compose kill postgres desk
if wait "$shoppers"; then
  echo "the customers were done before the power went, so this proved nothing" >&2
  exit 1
fi

echo "3. The power is back."
compose up --detach --wait
echo "   The database still has $(sql "SELECT count(*) FROM hits") hits."
compose run --rm --no-TTY shoppers | sed 's/^/   /'

echo "4. The orders are read, and that is killed as well."
compose run --rm --no-TTY --name crolab-drill refresh > /dev/null 2>&1 &
refresh=$!
wait_for_rows orders 1
docker kill crolab-drill > /dev/null 2>&1 || echo "   This machine was faster than the cut."
wait "$refresh" || true
echo "   The database has $(sql "SELECT count(*) FROM orders") orders."

echo "5. They are read again."
compose run --rm --no-TTY refresh | sed 's/^/   /'

echo "6. Is anything lost, or counted twice?"
echo
compose run --rm --no-TTY truth
