#!/bin/bash
set -euo pipefail
cd /odoo/ops
exec 9>/run/payobook-maintenance.lock
flock -n 9 || { logger -p daemon.warning -t payobook 'Maintenance already running'; exit 1; }
trap 'logger -p daemon.err -t payobook "Maintenance failed at line $LINENO"' ERR
report() {
    used=$(df --output=pcent /odoo | tail -1 | tr -dc 0-9)
    level=info
    if ((used >= 90)); then level=crit
    elif ((used >= 85)); then level=err
    elif ((used >= 75)); then level=warning
    fi
    logger -p daemon.$level -t payobook "$1 disk=$used% load=$(cut -d' ' -f1 /proc/loadavg)"
    date -Is
    df -h /odoo
}
report start
python3 nightly_backup.py
for attempt in 1 2 3; do
    if timeout 600 python3 daily_cleanup.py --apply; then
        report complete
        exit 0
    fi
    logger -p daemon.warning -t payobook "Cleanup incomplete on attempt $attempt"
    sleep 120
done
logger -p daemon.err -t payobook 'Daily cleanup failed after three attempts'
exit 1
