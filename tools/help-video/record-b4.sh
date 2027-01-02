#!/bin/sh
# Run only the ten Hiring cases, stopping on the first failed guide.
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
node -e "const {pw, people} = require('./cases/common'); pw(people.hr.login); pw(people.manager.login)"
for name in open-a-role add-a-candidate move-a-candidate-on arrange-an-interview \
    chase-interview-feedback send-an-offer turn-a-candidate-down publish-a-role \
    confirm-someone-joined ask-for-a-hiring-request
do
    node run.js "office.$name" --lang all
done
