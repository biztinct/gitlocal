#!/bin/sh
# Put the practice database back to its seeded state before a recording.
# Fixed names on the private loopback engine only.
set -e
unset PGHOSTADDR PGSERVICE PGDATABASE PGUSER
export PGHOST=127.0.0.1 PGPORT=5544
snapshot=hv_seeded
case "${1-}" in
  --b7-main)
    case "${HV_SCREEN:-en}" in en|vi) ;; *) echo 'Across areas uses English or Vietnamese screens.' >&2; exit 1 ;; esac
    snapshot=hv_b7_main ;;
  --b6-main)
    case "${HV_SCREEN:-en}" in en|vi) ;; *) echo 'Set-up uses English or Vietnamese screens.' >&2; exit 1 ;; esac
    snapshot=hv_b6_main ;;
  --b5-main)
    case "${HV_SCREEN:-en}" in en|vi) ;; *) echo 'Leave uses English or Vietnamese screens.' >&2; exit 1 ;; esac
    snapshot=hv_b5_main ;;
  --b4-main) snapshot=hv_b4_main ;;
  --b3-main) snapshot=hv_b3_main ;;
  --b2-main) snapshot=hv_b2_main ;;
  --b1-main) snapshot=hv_b1_main ;;
  --b1-bank) snapshot=hv_b1_bank ;;
  --n4) snapshot=hv_n4_seeded ;;
  --n4-exit) snapshot=hv_n4_exit ;;
  --office) snapshot=hv_office_seeded ;;
  '') ;;
  *) echo 'Unknown practice snapshot' >&2; exit 1 ;;
esac
# Personal notes, uploaded PDFs and shift names have just one stored language.
case "${HV_SCREEN:-en}" in
  en) ;;
  vi) snapshot=${snapshot}_vi ;;
  id) snapshot=${snapshot}_id ;;
  *) echo 'Unknown practice screen language' >&2; exit 1 ;;
esac
psql postgres -Atc "select 1 from pg_database where datname='$snapshot'" | grep -q 1 || {
  echo "Missing private $snapshot on 127.0.0.1:5544. Leaving hv_demo unchanged." >&2
  exit 1
}
dropdb --force --if-exists hv_demo
createdb -S file_copy -T "$snapshot" hv_demo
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
