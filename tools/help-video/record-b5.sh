#!/bin/sh
# Run only the eleven Leave cases, stopping on the first failed guide.
set -eu
cd "$(dirname "$0")"
export HV_BASE=http://127.0.0.1:8169
if [ ! -d node_modules ]; then
    export NODE_PATH="$PWD/../../../helpvideos/tools/help-video/node_modules${NODE_PATH:+:$NODE_PATH}"
fi
if [ ! -f accounts.local.json ]; then
    source_map="$PWD/../../../helpvideos/tools/help-video/accounts.local.json"
    test -f "$source_map" || { echo 'Missing private practice login map.' >&2; exit 1; }
    ln -s "$source_map" accounts.local.json
fi
node -e "const {pw, people} = require('./cases/common'); pw(people.hr.login)"
for name in apply-leave-for-someone check-a-leave-balance \
    see-who-is-off add-leave-days \
    refuse-a-leave-request download-leave-records \
    add-public-holidays change-who-approves-leave \
    add-a-kind-of-leave set-leave-rules-for-a-group cancel-approved-leave
do
    node run.js "office.$name" --lang all
done
