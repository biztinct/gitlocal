#!/bin/sh
# Local practice engine only. Stop the practice app before making snapshots.
set -eu
unset PGHOSTADDR PGSERVICE PGDATABASE PGUSER HV_N4 HV_B1 HV_B2 HV_B3 HV_B4 HV_B5 HV_B6 HV_B7
export PGHOST=127.0.0.1 PGPORT=5544 HV_OFFICE=1
test -f tools/help-video/seed/seed.py || exit 1
base="$HOME/odoo19"
app() {
    "$base/venv/bin/python" "$base/odoo/odoo-bin" "$@" -c "$base/odoo-local.conf" \
        --db_host=127.0.0.1 --db_port=5544 --db_user="$USER" \
        --addons-path="$base/odoo/addons,$base/odoo/odoo/addons,$PWD" \
        -d hv_demo --db-filter='^hv_demo$' --max-cron-threads=0 \
        --smtp=127.0.0.1 --smtp-port=1
}
case "${1-}" in
    en) suffix= ;;
    vi) suffix=_vi ;;
    serve) unset HV_PASSWORD
        app --http-interface=127.0.0.1 --http-port=8169 --gevent-port=8170
        exit ;;
    *) echo 'Choose en, vi or serve.' >&2; exit 1 ;;
esac
export HV_SCREEN="$1"
: "${HV_PASSWORD:?Set the private practice login first}"
restore() {
    psql -X postgres -Atc "select 1 from pg_database where datname='$1'" | grep -qx 1 || {
        echo "Missing $1. Prepare today's practice copy first." >&2
        exit 1
    }
    dropdb --if-exists hv_demo
    createdb -S file_copy -T "$1" hv_demo
}
seed() {
    output=$(app shell --no-http < tools/help-video/seed/seed.py) || exit 1
    printf '%s\n' "$output" | grep '^HV SEED OK '
}
save_twice() {
    first=$(seed)
    printf '%s\n' "$first"
    second=$(seed)
    printf '%s\n' "$second"
    [ "$first" = "$second" ] || { echo 'Seed changed on the second pass.' >&2; exit 1; }
    dropdb --if-exists "$1"
    createdb -S file_copy -T hv_demo "$1"
    echo "Saved $1"
}
restore "hv_office_seeded$suffix"
modules=pb_home_hub,pb_approval_config,pb_business_trip,pb_me_expense,pb_ask_hr,pb_me_portal_comm,pb_compliance_hub,pb_hr_govt,pb_govt_reports,pb_employee_vault,pb_audit,pb_payrun_results,pb_insights_hub,pb_report_builder,pb_payai_reports,pb_help_videos
app --no-http --stop-after-init -i "$modules" -u "pb_hub,pb_learn,pb_me_portal,biz_access,pb_form_lines,pb_payroll_ai_insights,$modules" --i18n-overwrite
export HV_B7=main
save_twice "hv_b7_main$suffix"
