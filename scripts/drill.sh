#!/usr/bin/env bash
# Kills the work twice in the middle: while the hits of ten weeks arrive, and while the orders are
# read. What the desk had called saved has to be there afterwards. Then everything is done again, and
# the count has to be right as if nothing had happened.
set -euo pipefail
cd "$(dirname "$0")/.."

compose() { docker compose --progress quiet "$@" < /dev/null; }
sql() { compose exec -T postgres psql --username postgres --dbname crolab --quiet --tuples-only --no-align --command "$1"; }
fail() { echo "$1" >&2; exit 1; }

# The database itself looks, a hundred times a second. From out here it would take too long to be
# in time for the orders.
wait_for_rows() { # table, rows
  sql "DO \$\$ BEGIN
    FOR look IN 1..6000 LOOP
      IF (SELECT count(*) FROM $1) >= $2 THEN RETURN; END IF;
      PERFORM pg_sleep(0.01);
    END LOOP;
    RAISE 'there were never $2 rows in $1';
  END \$\$"
}

told=$(mktemp)
trap 'rm -f "$told"' EXIT

echo "1. The desk forgets everything, and the customers come again."
compose up --detach --wait
sql "TRUNCATE hits, orders, orders_read"
sql "REFRESH MATERIALIZED VIEW visits"
compose run --rm --no-TTY shoppers > "$told" 2>&1 &
shoppers=$!
wait_for_rows hits 50000

echo "2. The database and the desk are killed."
compose kill postgres desk
if wait "$shoppers"; then fail "the customers were done before that, so this proved nothing"; fi
saved=$(sed -n 's/^the desk has gone, after it had saved \([0-9]*\) hits.*/\1/p' "$told")
if [ -z "$saved" ]; then fail "the customers did not say what was saved: $(cat "$told")"; fi

echo "3. They start again."
compose up --detach --wait
left=$(sql "SELECT count(*) FROM hits")
echo "   The desk had called $saved hits saved, and the database still has $left."
if [ "$left" -lt "$saved" ]; then fail "so some of them are lost"; fi
compose run --rm --no-TTY shoppers | sed 's/^/   /'

echo "4. The orders are read, and that is killed as well."
compose run --rm --no-TTY --name crolab-drill refresh > /dev/null 2>&1 &
refresh=$!
wait_for_rows orders 1
docker kill crolab-drill > /dev/null 2>&1 || true
if wait "$refresh"; then fail "the orders were all read before that, so this proved nothing"; fi
echo "   The database has $(sql "SELECT count(*) FROM orders") orders."

echo "5. They are read again."
compose run --rm --no-TTY refresh | sed 's/^/   /'

echo "6. Is anything lost, or counted twice?"
echo
compose run --rm --no-TTY truth
