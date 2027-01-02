#!/bin/sh
# Run from the worktree root with the practice app stopped. Only the named
# local recording copies are writable. Never force-disconnect another user.
set -eu
unset PGHOSTADDR PGSERVICE PGDATABASE PGUSER HV_N4 HV_B1 HV_B2 HV_B3
export PGHOST=127.0.0.1 PGPORT=5544 HV_OFFICE=1
test -f tools/help-video/seed/seed.py || exit 1
base="$HOME/odoo19"
app() {
    "$base/venv/bin/python" "$base/odoo/odoo-bin" "$@" -c "$base/odoo-local.conf" \
        --db_host=127.0.0.1 --db_port=5544 --db_user="$USER" \
        --addons-path="$base/odoo/addons,$base/odoo/odoo/addons,$PWD" \
        -d hv_demo --db-filter='^hv_demo$' --max-cron-threads=0
}
case "${1-}" in
    en) suffix= ;;
    vi) suffix=_vi ;;
    serve) unset HV_PASSWORD
        app --http-interface=127.0.0.1 --http-port=8169 --gevent-port=8170
        exit ;;
    *) echo 'Choose en, vi or serve.' >&2; exit 1 ;;
esac
# A single-variant retry keeps the other snapshots intact. All modes
# restore hv_demo, so wait until recording and the app stop.
case "${2-}" in
    '') variants='main' ;;
    main) variants="$2" ;;
    *) echo 'Use en or vi, optionally followed by main.' >&2; exit 1 ;;
esac
export HV_SCREEN="$1"
: "${HV_PASSWORD:?Set the private practice login first}"
source_db="hv_office_seeded$suffix"
psql -X postgres -Atc "select 1 from pg_database where datname='$source_db'" | grep -qx 1 || {
    echo "Missing $source_db. Prepare today's office snapshot first." >&2
    exit 1
}
seed() {
    output=$(app shell --no-http < tools/help-video/seed/seed.py) || exit 1
    printf '%s\n' "$output" | grep '^HV SEED OK '
}
for variant in $variants; do
    export HV_B3="$variant"
    dest="hv_b3_main$suffix"
    dropdb --if-exists hv_demo
    createdb -S file_copy -T "$source_db" hv_demo
    # Refresh Joining, the player, the Documents translation and menu spacing on this restored copy.
    # Keep both source snapshots and all other recording batches unchanged.
    app --no-http --stop-after-init -u pb_joining,pb_help_videos,pb_employee_vault,pb_hub --i18n-overwrite
    first=$(seed)
    printf '%s\n' "$first"
    second=$(seed)
    printf '%s\n' "$second"
    [ "$first" = "$second" ] || { echo "Seed changed on the second pass." >&2; exit 1; }
    dropdb --if-exists "$dest"
    createdb -S file_copy -T hv_demo "$dest"
    echo "Saved $dest"
done
