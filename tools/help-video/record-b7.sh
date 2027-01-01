#!/bin/sh
# Run only the ten Across areas cases, stopping on the first failed guide.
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
for name in approve-from-the-inbox approve-several-from-the-inbox \
    prepare-a-government-report download-the-payroll-report \
    build-your-own-report ask-payai-for-a-report \
    answer-an-hr-question send-an-announcement \
    check-an-expense-claim see-who-changed-something
do
    node run.js "office.$name" --lang all
done
