#!/bin/sh
# Put the practice database back to its seeded state before a recording.
# Fixed names, local socket only: it cannot reach any other database or server.
set -e
unset PGHOSTADDR PGSERVICE PGDATABASE PGUSER
# The practice databases live in their own small Postgres (seed/README: "Private database engine"),
# so a reset never waits on the shared one. Loopback and port 5544 only.
export PGHOST=127.0.0.1 PGPORT=5544
dropdb --force --if-exists hv_demo
createdb -S file_copy -T hv_seeded hv_demo
# The running local app loses its connections on the drop. Wake it before the recorder signs in:
# two good answers from the sign-in page, then its style and script files.
B="${HV_BASE:-http://127.0.0.1:8169}"
case "$B" in http://127.0.0.1:*|http://localhost:*) ;; *) echo "reset.sh: refusing base $B" >&2; exit 1;; esac
ok=0; n=0
while [ "$ok" -lt 2 ] && [ "$n" -lt 40 ]; do
  n=$((n+1))
  if [ "$(curl -s -o /dev/null -m 20 -w '%{http_code}' "$B/web/login?db=hv_demo")" = 200 ]; then ok=$((ok+1)); else ok=0; sleep 2; fi
done
for a in $(curl -s -m 30 "$B/web/login?db=hv_demo" | grep -o '/web/assets/[^"]*' | sort -u); do curl -s -o /dev/null -m 120 "$B$a" || true; done
curl -s -o /dev/null -m 60 "$B/my/home" || true
