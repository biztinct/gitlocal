# APPROVALS P8 — several HR leads ("any one of"), and stuck requests re-try by themselves

Owner rulings 2026-12-10 08:08 Sydney:
- **O1** The "HR lead" responsibility accepts SEVERAL people; any one of them can approve; the first to
  decide decides. Named on Approvals › People & backups, shown as "Any one of …" (as "Bank signatory" is).
- **O2** A request that is stuck because nobody could be found re-tries by itself (hourly, and once after
  an upgrade) and moves on when its people can be found. The manual "Try again now it is set up" stays.

Work ONLY in `/Users/adity/Documents/GitHub/gitlocal-worktrees/approvals-p8` (branch `approvals-p8`, cut
from `origin/19.1` @ 0655dc25d). No push, no release, no server. Another agent is working in a different
worktree on `pb_timeoff` — do not touch `pb_timeoff` unless a test of yours proves it must change (then the
smallest diff, and say so loudly in the report). Standing rules: the word "Odoo" never in a user-visible
string; no customer names in strings, fixtures or tests; vi_VN + id_ID for every new/changed string in the
modules' `.po` files (append as text; a PO entry needs the exact msgid, the source reference and must parse);
no credentials or customer data in commits; never commit screenshots or `outputs/`.

## Verified facts (do not re-derive)

- `biz.approval.role.is_pool` exists; only `signatory` is a pool today. Resolution:
  `biz_approval_workflow/models/engine.py:380-412` (`_resolve_step_people`: pool → `row.pool_user_ids or
  row.user_id`; non-pool → `row.user_id` + `backup_user_id`). Backup rule: engine.py ~:490-525 (the backup
  takes the seat only on a conflict). Assign screen: `pb_approval_config/models/matrix_facade.py:601, 884,
  926, 968-1001`; `pb_approval_config/static/src/xml/people.xml:111-126, 197-245`.
- Stuck requests: `request.state == 'blocked'`; `engine.repair(request)` engine.py ~:1518-1565 re-resolves
  blocked steps, creates seats, calls `_activate_next`; it starts with `_require_config()` (a person with
  approval-setup rights). Screen button: `pb_approval_config/static/src/js/request_drawer.js:241`,
  `inbox.xml:648`.
- Why requests got stuck on live: a manager with a portal login could not hold a seat before
  `_portal_supervisor_companies` became automatic (`biz_approval_workflow/models/portal_supervisor.py`,
  live since 2026-12-09). Leave requests filed before that stay blocked with "No manager is recorded…".
- Live, read-only, 2026-12-10 08:08: blocked requests — payobook 1, p0clone 2, rize 2, others 0. On rize,
  `hr_lead` has rows: company-wide (holder + a backup), three pay-scheme-scoped rows, one for a second
  company; one archived row. Every row has exactly one `user_id`.
- Leave also mirrors open seats on `hr_leave_approval_seat_rel` (`pb_timeoff/models/hr_leave_approval.py`)
  — a repaired request must end with that mirror correct (it is maintained by pb_timeoff's own hooks; prove
  it in a test with pb_timeoff installed, do not edit pb_timeoff).

## Part A — HR lead takes several people

- `hr_lead` becomes a pool role on every database at upgrade (role rows are data — find how `signatory` is
  declared and whether the role data is `noupdate`; if so set the flag in a post-migration, idempotent).
- Existing rows: the current `user_id` becomes the only pool member (so nothing changes for anyone until an
  administrator adds people). The stored backup is NOT silently added to the pool — a pool has no backup;
  the screen then no longer shows a backup for HR lead. Report per database how many rows had a backup (the
  release note must tell the owner to add that person to the pool if wanted). Do not delete the backup
  value in the migration (keep it recoverable); the engine simply does not use it for pool roles — confirm.
- Every reader that assumes ONE HR lead must cope with several: grep for `hr_lead`, `.user_id` on
  responsibility rows, `_people_payload`, inbox/"waiting for" labels, e-mail/notification recipients,
  `pb_timeoff` approver labels ("the HR team" wording is fine), pay-run / payslip / lifecycle routes that
  name the HR lead, the PayAI/dock "Needs you" list. List each reader in the report with what it does now.
- Rules that must hold with several people (tests): the first decision closes the step for all (other seats
  no longer open, nobody can decide twice); a pool member who is the requester/maker/subject cannot decide
  their own request, the others can; if EVERY pool member is conflicted the request says so plainly (same
  sentence the signatory pool uses) instead of deadlocking silently; removing a person from the pool while
  a request waits leaves it decidable by the rest; a portal login that cannot hold a seat cannot be put in
  the pool (same refusal as today).
- Screen: People & backups shows "Any one of A, B" for HR lead with Change opening the multi-pick (the
  existing pool path); the per-scheme HR lead boxes behave the same. No new screen.
- Open requests waiting on the HR lead when a person is ADDED: they should become decidable by the new
  person too (find what `signatory` does on pool change; if it does nothing, add the seat for open steps
  and test it; say which).

## Part B — stuck requests re-try by themselves

- A scheduled job (hourly) on the engine: for every `blocked` request, run the same logic as `repair`
  without the config-rights check (split `repair` into the gated public method and an internal one; the
  internal one is not callable over RPC — leading underscore), each request in its own savepoint, failures
  logged and skipped, never raising. Idempotent: a still-blocked request is left exactly as it was (no new
  event row, no write_date churn, no message) — test by snapshot.
- Also run once at the end of the module upgrade (post-migration or `_register_hook`-free equivalent the
  codebase already uses), so the stuck ones clear at release.
- When a request does move on, exactly the normal "your turn" behaviour happens once (same notification
  path as a fresh activation) — no duplicates on later runs. E-mail: several databases deliberately have
  outgoing mail off and the demo database must not mail demo people; use only the existing notification
  path, add no new mail, and state in the report exactly what is sent to whom when a request un-sticks.
- The job is created `noupdate`, active, interval 1 hour, with a neutral name ("Approvals: re-try stuck
  requests"). Bound the work per run (e.g. 200 requests, oldest first) and stay cheap when nothing is stuck
  (one count query).
- Leave: after an automatic repair of a leave request the leave's own state/approver mirror is what a manual
  repair produces (test with pb_timeoff installed: manager portal login gains a direct report → blocked
  leave request → job run → manager seat open, mirror row present, manager can approve from the portal
  route).

## Tests (numbered; report each by name)

Baseline first on a fresh copy, known baseline failures compared BY NAME before/after.
T1 role flag set by upgrade on a copy that had it unset; idempotent. T2 existing holder is the only member;
backup kept in storage, unused. T3 the five pool rules of Part A. T4 person added while a request waits.
T5 each single-holder reader found in the grep — one test or a stated reason none is needed. T6 job:
un-sticks when resolvable; leaves untouched when not (snapshot); one failing request does not stop the
rest; bounded; second run sends nothing. T7 leave end-to-end as above. T8 upgrade run-once clears a stuck
request on a kept copy and writes nothing else (snapshot of requests, seats, leaves, mail messages for
non-blocked requests). T9 full suites of biz_approval_workflow, pb_approval_config, biz_access, pb_timeoff
(approval tests), pb_me_team, and any module whose reader you changed. T10 translations parse. T11 browser
on a local copy: People & backups shows "Any one of …", add a second HR lead, that person sees and approves
a waiting request, the first person's list clears; a stuck request clears after running the job; Vietnamese;
phone width; console clean.

## Report

`docs/handovers/approvals-p8/APPROVALS_P8_REPORT.md`: what was built (file:line), each test by name with
result, the reader table, what is sent when a request un-sticks, per-database migration effects to expect,
deviations, modules + new versions, suggested `tools/release.sh` tier. Feature-scoped commits, each ending
`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Summary to the caller under 300 words. On a
message starting PAUSE: finish the atomic step, commit work in progress, reply where you stopped.
