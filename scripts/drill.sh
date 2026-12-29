#!/usr/bin/env bash
# Kills the work twice in the middle: while the hits of ten weeks arrive, and while the orders are
# read. Then everything is done again, and the count has to be right as if nothing had happened.
set -euo pipefail
cd "$(dirname "$0")/.."

compose() { docker compose --progress quiet "$@" < /dev/null; }
sql() { compose exec -T postgres psql --username postgres --dbname crolab --quiet --tuples-only --no-align --command "$1"; }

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

run_until_killed() { compose run --rm --no-TTY --name crolab-drill "$1" > /dev/null 2>&1; }
kill_in_the_middle() { # its process, what it had to do
  docker kill crolab-drill > /dev/null 2>&1 || true
  if wait "$1"; then
    echo "$2 before that, so this proved nothing" >&2
    exit 1
  fi
}

echo "1. The desk forgets everything, and the customers come again."
compose up --detach --wait
sql "TRUNCATE hits, orders, orders_read"
sql "REFRESH MATERIALIZED VIEW visits"
run_until_killed shoppers &
shoppers=$!
wait_for_rows hits 50000

echo "2. The database and the desk are killed, and the customers with them."
compose kill postgres desk
kill_in_the_middle "$shoppers" "the customers were done"

echo "3. They start again."
compose up --detach --wait
echo "   The database still has $(sql "SELECT count(*) FROM hits") hits."
compose run --rm --no-TTY shoppers | sed 's/^/   /'

echo "4. The orders are read, and that is killed as well."
run_until_killed refresh &
refresh=$!
wait_for_rows orders 1
kill_in_the_middle "$refresh" "the orders were all read"
echo "   The database has $(sql "SELECT count(*) FROM orders") orders."

echo "5. They are read again."
compose run --rm --no-TTY refresh | sed 's/^/   /'

echo "6. Is anything lost, or counted twice?"
echo
compose run --rm --no-TTY truth
