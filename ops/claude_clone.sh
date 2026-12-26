#!/usr/bin/env bash
# =============================================================================
#  ops/claude_clone.sh — Claude's own server test copy (owner decision 2026-12-07,
#  AGENTS.md "Sydney release hours and clone testing", SETTINGSFLOW P6 §6).
#
#  Run it from a checkout on your own computer. It drives Payobook19v2 over ssh:
#
#    ops/claude_clone.sh up [modules-to-upgrade]   copy p0clone -> claude_clone, stage
#                                                  THIS commit's custom modules, neutralise,
#                                                  upgrade the modules, start the copy
#                                                  (+name installs a module it does not have)
#    ops/claude_clone.sh status                    is the copy running, and its last log lines
#    ops/claude_clone.sh tunnel                    prints the ssh tunnel to browse it
#    ops/claude_clone.sh stop                      stop the copy (the service only)
#    ops/claude_clone.sh drop                      stop it, retire only an unchanged registered clone
#
#  SAFETY RAILS — every one of them is fixed in this file, never taken from an argument:
#    * the copy's service is `claude-clone`, on 127.0.0.1:8099 only, one worker, no
#      scheduled jobs (--max-cron-threads=0), memory and CPU capped (MemoryMax=1500M,
#      CPUQuota=100%), its own data directory /tmp/claude-clone/data;
#    * its database is `claude_clone`, copied ONLY from `p0clone` (a non-production
#      clone) with `pg_dump | psql` — never `createdb -T` on a database in use, never
#      rize, sudima, payobook or payobook_template. It is owned by postgres, so the live
#      server neither lists it, serves it, nor runs its scheduled jobs; jobs and mail
#      servers are also switched off right after the copy and again after the upgrade;
#    * it is neutralised (`odoo-bin neutralize`) BEFORE it is upgraded or started, so
#      email and integrations are off;
#    * the copy's modules are THIS commit's custom modules (git archive of HEAD) in
#      /tmp/claude-clone/addons, ahead of the server's own addons directory, which is
#      only read. Nothing is written to /odoo/odoo-server/addons;
#    * stop / drop touch only the `claude-clone` service, the `claude_clone` database and
#      /tmp/claude-clone. odoo-server, nginx and PostgreSQL are never started, stopped or
#      restarted by this script;
#    * every START / DONE goes into /opt/deploy-notes.md.
# =============================================================================
set -euo pipefail

HOST="${CLAUDE_CLONE_HOST:-Payobook19v2}"
# ---- fixed names (do not parameterise) ----
UNIT="claude-clone"
DB="claude_clone"
SOURCE_DB="p0clone"
ROOT="/tmp/claude-clone"
PORT=8099
GEVENT=8098
ODOO="/odoo/odoo-server/odoo-bin"
CONF="/etc/odoo-server.conf"
SERVER_ADDONS="/odoo/odoo-server/addons"
NOTES="/opt/deploy-notes.md"
WHO="${WHO:-Claude clone}"

die() { echo "claude_clone: $*" >&2; exit 1; }
remote() { ssh -o ConnectTimeout=20 "$HOST" "$@"; }

# The remote half. Runs as the ssh user with sudo; every name above is baked in.
remote_script() {
  cat <<EOF
set -euo pipefail
UNIT="$UNIT"; DB="$DB"; SOURCE_DB="$SOURCE_DB"; ROOT="$ROOT"; PORT=$PORT; GEVENT=$GEVENT
ODOO="$ODOO"; CONF="$CONF"; SERVER_ADDONS="$SERVER_ADDONS"; NOTES="$NOTES"; WHO="$WHO"
note() { echo "\$(date -u '+%Y-%m-%d %H:%M UTC') | \$WHO | \$1 | \$2" | sudo tee -a "\$NOTES" > /dev/null; }
[ "\$DB" = "claude_clone" ] && [ "\$SOURCE_DB" = "p0clone" ] && [ "\$UNIT" = "claude-clone" ] || { echo "rails broken"; exit 1; }
common_args="-c \$CONF -d \$DB --db-filter= --addons-path=\$ROOT/addons,\$SERVER_ADDONS --data-dir=\$ROOT/data --workers=0 --max-cron-threads=0 --no-database-list"
stop_unit() {
  if systemctl is-active --quiet "\$UNIT"; then sudo systemctl stop "\$UNIT"; fi
  sudo systemctl reset-failed "\$UNIT" 2>/dev/null || true
}
EOF
}

cmd="${1:-}"; shift || true
case "$cmd" in
  up)
    MODULES="${1:-}"
    [ -n "$MODULES" ] || die "name the modules to upgrade, comma-separated (e.g. pb_settings,pb_guided_studio)"
    # a leading + installs a module the copy does not have yet, as in tools/release.sh
    [[ "$MODULES" =~ ^\+?[a-z0-9_]+(,\+?[a-z0-9_]+)*$ ]] || die "module names only (a leading + installs a new one)"
    INSTALL="$(echo "$MODULES" | tr ',' '\n' | sed -n 's/^+//p' | paste -sd, -)"
    UPGRADE="$(echo "$MODULES" | tr ',' '\n' | { grep -v '^+' || true; } | paste -sd, -)"
    MODULES="${MODULES//+/}"
    MODE="${UPGRADE:+-u $UPGRADE}${INSTALL:+ -i $INSTALL}"
    git rev-parse --is-inside-work-tree > /dev/null || die "run it from the repository"
    COMMIT="$(git rev-parse HEAD)"
    [ -z "$(git status --porcelain -- $(echo "$MODULES" | tr ',' ' '))" ] || die "the modules to upgrade have uncommitted changes: commit first (the copy runs HEAD)"
    # The custom modules = every module of this commit that is not one of the server's
    # own standard addons (CLAUDE.md: never ship the repo's old copies of those).
    STANDARD="$(remote "sudo -n git -C /odoo/odoo-server ls-files addons | cut -d/ -f2 | sort -u")"
    [ -n "$STANDARD" ] || die "could not read the server's standard addon list"
    CUSTOM="$(git ls-tree -d --name-only HEAD | while read -r d; do
      if git cat-file -e "HEAD:$d/__manifest__.py" 2>/dev/null && ! grep -qx "$d" <<< "$STANDARD"; then echo "$d"; fi; done)"
    for m in $(echo "$MODULES" | tr ',' ' '); do grep -qx "$m" <<< "$CUSTOM" || die "$m is not a custom module of this commit"; done
    STAGE="$(mktemp -d)"; trap 'rm -rf "$STAGE"' EXIT
    # shellcheck disable=SC2086
    git archive --format=tar HEAD $CUSTOM | tar -x -C "$STAGE"
    # belt and braces: nothing but the custom modules may sit ahead of the server's addons
    for d in "$STAGE"/*; do grep -qx "$(basename "$d")" <<< "$CUSTOM" || rm -rf "$d"; done
    echo "claude_clone: staging $(echo "$CUSTOM" | wc -l | tr -d ' ') custom modules of ${COMMIT:0:9}"
    # A previous or active clone belongs to its creating session until released.
    remote "sudo -n test -x /odoo/ops/clone_cleanup.py && sudo -n test ! -e $ROOT && sudo -n test ! -L $ROOT && sudo -n -u postgres psql -XAtc \"SELECT count(*) FROM pg_database WHERE datname='$DB'\" | grep -qx 0" || die "check the registry and previous clone before starting"
    remote "sudo -n mkdir -m 755 $ROOT && sudo -n mkdir -p $ROOT/incoming && sudo -n chown \$(id -un) $ROOT/incoming"
    rsync -az --delete --exclude=__pycache__ --exclude='*.pyc' "$STAGE"/ "$HOST:$ROOT/incoming/"
    { remote_script; cat <<EOF
note START "claude_clone up | from \$SOURCE_DB | commit $COMMIT | ${MODE# }"
# every START needs its DONE: tools/release.sh refuses to run while a START is open (NOTES_BUSY, SF52)
trap 'note DONE "claude_clone up | stopped on an error, see \$ROOT/*.log"' ERR
sudo mv "\$ROOT/incoming" "\$ROOT/addons" && sudo chown -R odoo:odoo "\$ROOT/addons"
sudo mkdir -p "\$ROOT/data" && sudo chown odoo:odoo "\$ROOT/data" "\$ROOT"
# Create a new database only. A previous clone must be retired separately.
# OWNED BY postgres, NOT odoo (SF51): the live server lists only the databases its own user
# owns, so its scheduled-job workers never run the copy's jobs (memory copy-db-runs-live-crons)
# and the live sites never serve it. The copy's own process names it with -d and an EMPTY
# --db-filter, so it does not need to list it either. odoo still owns every table (the dump's
# own ALTER ... OWNER) and is granted the schema for the tables an upgrade adds.
sudo -u postgres createdb -O postgres "\$DB"
sudo -u postgres psql -q -v ON_ERROR_STOP=1 -d "\$DB" -c "grant all on schema public to odoo; grant connect, temporary on database \$DB to odoo;"
sudo -u postgres pg_dump "\$SOURCE_DB" | sudo -u postgres psql -q -v ON_ERROR_STOP=1 -d "\$DB" 2>&1 | sudo tee "\$ROOT/restore.log" > /dev/null
sudo -u postgres psql -q -d "\$DB" -c "update ir_cron set active=false; update ir_mail_server set active=false; update fetchmail_server set active=false;" 2>/dev/null \
  || sudo -u postgres psql -q -d "\$DB" -c "update ir_cron set active=false; update ir_mail_server set active=false;"
# pictures and files: hard links into the copy's own data directory (same disk, no extra space;
# the copy writes new files beside them and never edits a file in place)
SRC_FS="/odoo/.local/share/Odoo/filestore/\$SOURCE_DB"
if [ -d "\$SRC_FS" ] && [ ! -e "\$ROOT/data/filestore/\$DB" ]; then
  sudo -u odoo mkdir -p "\$ROOT/data/filestore"
  sudo cp -al "\$SRC_FS" "\$ROOT/data/filestore/\$DB" 2>/dev/null || echo "filestore not linked (different disk): pictures will be missing"
  sudo chown -R odoo:odoo "\$ROOT/data/filestore/\$DB" 2>/dev/null || true
fi
# neutralise FIRST: outgoing mail, integrations and scheduled jobs off
sudo -u odoo python3 "\$ODOO" neutralize -c "\$CONF" -d "\$DB" --addons-path="\$ROOT/addons,\$SERVER_ADDONS" --data-dir="\$ROOT/data" 2>&1 | sudo tee "\$ROOT/neutralize.log" > /dev/null
sudo -u postgres psql -q -d "\$DB" -c "update ir_cron set active=false; update ir_mail_server set active=false; delete from ir_attachment where url like '/web/assets/%';"
# upgrade under the same caps as the service
sudo systemd-run --unit="\$UNIT-upgrade" --collect --wait -p MemoryMax=1500M -p CPUQuota=100% -p User=odoo \
  /usr/bin/python3 "\$ODOO" \$common_args $MODE --stop-after-init --http-port=\$((PORT-3)) --gevent-port=\$((PORT-4)) \
  --logfile="\$ROOT/upgrade.log"
sudo grep -E " (ERROR|CRITICAL) " "\$ROOT/upgrade.log" | head -20 || true
# an upgrade may load scheduled jobs again: off once more before the copy starts
sudo -u postgres psql -Xq -v ON_ERROR_STOP=1 -d "\$DB" -c "update ir_cron set active=false; update ir_mail_server set active=false; update fetchmail_server set active=false;"
sudo systemd-run --unit="\$UNIT" --collect -p MemoryMax=1500M -p CPUQuota=100% -p User=odoo \
  /usr/bin/python3 "\$ODOO" \$common_args --http-interface=127.0.0.1 --http-port=\$PORT --gevent-port=\$GEVENT \
  --logfile="\$ROOT/clone.log"
for i in \$(seq 1 60); do curl -s -o /dev/null "http://127.0.0.1:\$PORT/web/login" && break; sleep 2; done
code=\$(curl -s -o /dev/null -w '%{http_code}' "http://127.0.0.1:\$PORT/web/login")
sudo /odoo/ops/clone_cleanup.py register "\$DB" "\$PORT" "Claude clone ${COMMIT:0:9}" --disposable
note DONE "claude_clone up | 127.0.0.1:\$PORT answers \$code | commit $COMMIT"
echo "claude-clone is up on 127.0.0.1:\$PORT (HTTP \$code)"
EOF
    } | remote bash -s
    ;;
  status)
    { remote_script; cat <<'EOF'
systemctl is-active "$UNIT" || true
sudo -u postgres psql -Atc "select datname from pg_database where datname='claude_clone'"
sudo tail -5 "$ROOT/clone.log" 2>/dev/null || true
EOF
    } | remote bash -s
    ;;
  tunnel)
    echo "ssh -N -L $PORT:127.0.0.1:$PORT $HOST    # then open http://localhost:$PORT/web/login?db=$DB"
    ;;
  stop)
    { remote_script; cat <<'EOF'
stop_unit
note DONE "claude_clone stop | the claude-clone service is stopped"
echo "claude-clone stopped"
EOF
    } | remote bash -s
    ;;
  drop)
    { remote_script; cat <<'EOF'
note START "claude_clone drop | service, database claude_clone, /tmp/claude-clone"
trap 'note DONE "claude_clone drop | needs review"' ERR
stop_unit
sudo /odoo/ops/clone_cleanup.py finish "$DB" --apply
note DONE "claude_clone drop | gone"
echo "claude-clone dropped"
EOF
    } | remote bash -s
    ;;
  *)
    sed -n '2,33p' "$0"; exit 2 ;;
esac
