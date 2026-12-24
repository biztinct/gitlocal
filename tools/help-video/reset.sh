#!/bin/sh
# Put the practice database back to its seeded state before a recording.
# Fixed names, local socket only: it cannot reach any other database or server.
set -e
unset PGHOST PGHOSTADDR PGPORT PGSERVICE PGDATABASE PGUSER
dropdb --force --if-exists hv_demo
createdb -T hv_seeded hv_demo
