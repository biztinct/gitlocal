#!/bin/sh
# Private Postgres for the help-video practice database (port 5544), so resets do not wait on the shared one.
set -e
unset PGHOSTADDR PGSERVICE PGDATABASE PGUSER
export PGHOST=127.0.0.1 PGPORT=5544
export LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
D="$HOME/odoo19/hv-pg"
if [ ! -f "$D/PG_VERSION" ]; then
  initdb -D "$D" -E UTF8 --locale=C >/dev/null
  cat >> "$D/postgresql.conf" <<C
port = 5544
listen_addresses = '127.0.0.1'
fsync = off
synchronous_commit = off
full_page_writes = off
max_connections = 60
shared_buffers = 256MB
C
fi
pg_ctl -D "$D" -l "$D/server.log" -w start >/dev/null 2>&1 || true
psql postgres -Atc "select 1" >/dev/null
psql postgres -Atc "select 1 from pg_database where datname='hv_seeded'" | grep -q 1 || {
  echo 'Missing private hv_seeded on 127.0.0.1:5544. Restore a current practice snapshot before resetting hv_demo.' >&2
  exit 1
}
dropdb --force --if-exists hv_demo; createdb -S file_copy -T hv_seeded hv_demo
psql hv_demo -Atc "select 'employees', count(*) from hr_employee"
echo HVPG-READY
