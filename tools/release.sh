#!/bin/bash
# Ship committed custom modules and run the release under the server's deployment lock.
# tools/release.sh <looks|normal|risky> <sync,csv> [upgrade,csv]; +name installs on selected databases, +name@db only on db.
set -euo pipefail
PREVIEW=0
if [[ ${1:-} == --preview ]]; then PREVIEW=1; shift; fi
CLONE_SECONDS=${CLONE_SECONDS:-}
TIER=${1:?release tier required}; MODS=${2:?module list required}; UP=${3:-$MODS}; HOST=${HOST:-Payobook19v2}
REPO=$(cd "$(dirname "$0")/.." && pwd); cd "$REPO"
. "$REPO/ops/release_window.sh"
case "$TIER" in looks|normal|risky) ;; *) echo "Expected looks, normal or risky" >&2; exit 2;; esac
[ "$TIER" != looks ] || UP=-
[[ "$MODS" =~ ^[a-z][a-z0-9_]*(,[a-z][a-z0-9_]*)*$ ]] || { echo "Invalid module list" >&2; exit 2; }
[[ "$UP" == - || "$UP" =~ ^[+a-z0-9_@]+(,[+a-z0-9_@]+)*$ ]] || { echo "Invalid upgrade list" >&2; exit 2; }
for entry in ${UP//,/ }; do
  [[ "$entry" == - || "$entry" =~ ^[a-z][a-z0-9_]*$ || "$entry" =~ ^\+[a-z][a-z0-9_]*(@[a-z][a-z0-9_]*)?$ ]] || { echo "Invalid action: $entry" >&2; exit 2; }
  name=${entry#+}; name=${name%@*}
  [[ "$name" == - || ",$MODS," == *",$name,"* ]] || { echo "Upgrade module must be staged: $name" >&2; exit 2; }
done
COMMIT=$(git rev-parse HEAD)
# A held module must not slip into the scheduled combined release.
pending=$(git show "$COMMIT:docs/deploy/PENDING.md" | sed '/^## Released/,$d')
[[ "$pending" == *"## Pending"* ]] || { echo "Cannot verify owner holds" >&2; exit 2; }
for name in ${MODS//,/ }; do
  if grep -Fw "HOLD" <<< "$pending" | grep -Fw "$name" >/dev/null; then
    [[ "$PREVIEW" == 1 ]] || { echo "Owner hold: $name" >&2; exit 2; }
    echo "Owner hold: $name (preview only)"
  fi
done
DBS=${DBS-$(python3 ops/release_plan.py active)}
python3 ops/release_plan.py targets "$DBS"
if [[ $PREVIEW == 0 ]]; then payobook_release_window_open || exit 2; fi
# Owner rule 2026-12-02: what goes live must already be on GitHub's main branch (19.1).
git fetch -q origin 19.1 || { echo "Cannot reach GitHub to check 19.1" >&2; exit 2; }
[[ "$COMMIT" == "$(git rev-parse FETCH_HEAD)" ]] || { echo "Refused: $COMMIT is not on origin/19.1. Rebase onto origin/19.1 and 'git push origin HEAD:19.1' first." >&2; exit 2; }
STAGE=$(mktemp -d "${TMPDIR:-/tmp}/pb-release.XXXXXXXX")
trap 'rm -rf -- "$STAGE"' EXIT
# The server checkout is owned by the service account. An unreadable list must fail closed.
STD=$(ssh "$HOST" 'sudo -u odoo git -C /odoo/odoo-server ls-tree -d --name-only HEAD:addons')
[[ -n "$STD" ]] || { echo "Cannot verify the standard addon list" >&2; exit 2; }
for name in ${MODS//,/ }; do
  if grep -Fxq "$name" <<<"$STD"; then echo "Refused standard addon: $name" >&2; exit 2; fi
  src=$name
  [[ -f "$src/__manifest__.py" ]] || src=addons/$name
  [[ -f "$src/__manifest__.py" ]] || { echo "Missing module: $name" >&2; exit 2; }
  git diff --quiet HEAD -- "$src" || { echo "Commit the changes in $src before release" >&2; exit 2; }
  mkdir "$STAGE/$name"
  git archive "$COMMIT:$src" | tar -x -C "$STAGE/$name"
done
git diff --quiet HEAD -- ops/pb_release.sh ops/release_plan.py ops/release_window.sh ops/joining tools/release.sh || { echo "Commit release tool changes first" >&2; exit 2; }
mkdir "$STAGE/.release"
git archive "$COMMIT:ops" pb_release.sh release_plan.py release_window.sh joining | tar -x -C "$STAGE/.release"
expected=${RELEASE_PLAN:-}
if [[ $PREVIEW == 1 ]]; then expected=""; fi
ssh "$HOST" "sudo python3 - inventory ${MODS//,/ }" < "$STAGE/.release/release_plan.py" |
  python3 "$STAGE/.release/release_plan.py" preview "$STAGE" "$COMMIT" "$TIER" "$MODS" "$UP" "$DBS" "$CLONE_SECONDS" "$expected"
if [[ $PREVIEW == 1 ]]; then exit 0; fi
[[ "$expected" =~ ^[a-f0-9]{64}$ ]] || { echo "Run --preview and supply RELEASE_PLAN after approval" >&2; exit 2; }
RUN="pbrel-$(date -u +%Y%m%d-%H%M%S)-$$"
git fetch -q origin 19.1
[[ "$COMMIT" == "$(git rev-parse FETCH_HEAD)" ]] || { echo "Main changed during review. Preview again." >&2; exit 2; }
ssh "$HOST" "umask 077 && mkdir /tmp/$RUN-stage"
rsync -az "$STAGE/" "$HOST:/tmp/$RUN-stage/"
ssh "$HOST" "sudo chown -R root:root /tmp/$RUN-stage && sudo install -D -m 755 /tmp/$RUN-stage/.release/pb_release.sh /odoo/ops/pb_release.sh"
args=(sudo systemd-run --collect "--unit=$RUN" "--setenv=WHO=${WHO:-Claude}" "--setenv=COMMIT=$COMMIT" "--setenv=BACKUP=${BACKUP:-nightly}" "--setenv=FRESH_DBS=${FRESH_DBS:-}")
args+=("--setenv=RELEASE_PLAN=$expected" "--setenv=CLONE_SECONDS=$CLONE_SECONDS")
if [[ -n "${OWNER_APPROVED_RELEASE:-}" ]]; then args+=("--setenv=OWNER_APPROVED_RELEASE=$OWNER_APPROVED_RELEASE"); fi
if [[ -n "${DBS:-}" ]]; then args+=("--setenv=DBS=$DBS"); fi
args+=(/bin/bash /odoo/ops/pb_release.sh "$TIER" "/tmp/$RUN-stage" "$MODS" "$UP" "/tmp/$RUN")
printf -v remote '%q ' "${args[@]}"
ssh "$HOST" "$remote"
echo "Running $RUN (tier $TIER, commit $COMMIT)"
ssh "$HOST" "while ! sudo test -f /tmp/$RUN/done; do systemctl is-active --quiet $RUN || { sudo test -f /tmp/$RUN/done || { echo 'Release unit stopped without a result'; exit 1; }; }; sleep 4; done; sudo grep -E 'STEP|backup|upgrade|crons|warm|version|ROLLED|redaction' /tmp/$RUN/run.log; result=\$(sudo cat /tmp/$RUN/result); echo RESULT: \$result; test \"\$result\" = OK"
