# LEAVECANCEL — cancel or shorten approved leave from the back office

Owner request 31 Dec 2026: "build the screen for cancelling approved leave". Found while scripting the Leave
help videos (`docs/handovers/helpvideos/B5_NEEDS.md` on branch `hv-batch5`): in Workforce → Time Off the
decision buttons appear only on a waiting request; the person drawer lists approved requests with no control
to cancel them or change their dates. HR staff have no premium way to undo approved leave.

You work in worktree `leavecancel` (branch `leavecancel`, cut from `origin/19.1`). You do not commit, push,
deploy, or run the app or a database (your sandbox cannot reach them and cannot `git add` in a linked
worktree). Make it robust offline with tests; the orchestrator runs the upgrade, the app tests and the browser
walk and sends failures back.

## What to build (study first, then keep it small)
Study `pb_timeoff` (cockpit `static/src/js/pb_timeoff.js`, person drawer, `models/timeoff_request.py`,
`hr_leave_approval.py` incl. `_approval_withdraw` / `_pb_cancel_pending`, `leave_correction.py`,
`timeoff_records.py`, `leave_messages.py`), how the employee's own withdrawal works on the employee pages,
and how Attendance review / Weekly Close and pay data read approved leave. Reuse existing server paths
wherever one already does the right thing.

On an **approved** request, in the Time Off person drawer (and anywhere else the cockpit shows an approved
request with actions, e.g. the leave calendar's request panel — judge what is natural), an authorised person
gets two actions:

1. **Cancel leave** — the whole request. The days go back to the balance exactly as the engine does it today.
2. **Change dates** — shorten only (new first/last day inside the original range, half-day handling as the
   request form already supports). Lengthening or moving is a new request, not this. Balance returns the
   difference.

Both ask for a short reason (required), show a plain before/after ("5 days → 3 days · 2 days go back to
Annual leave"), then save. After saving: the request shows its new state, the running balance / leave records
show the entry with who did it, when and why, the employee gets the existing in-app/email message path used
for leave decisions (reuse `leave_messages.py`; never invent a new mail route), and the calendar no longer
shows the cancelled days.

## Rules (do not weaken)
- **Who:** the same people who may already correct a balance / act as leave officer for that employee
  (follow the existing server gate and its record rules; managers only if an existing rule already lets them
  decide that person's leave). Never widen who can see or change someone's leave. The server re-checks on
  every call; the buttons are hidden for others.
- **Days already locked or paid:** if any day to be removed sits in a locked week (Weekly Close) or in a
  finished pay run that already used it, refuse with a plain message that says which dates are locked and
  what to do instead (e.g. reopen the week first). Days not locked can still be removed by shortening. Find
  the existing lock checks; do not add a new locking concept. If no reliable check exists for pay runs, say
  so in the report and block only on what can be checked.
- **Approval routes:** cancelling approved leave is an officer action with a recorded reason; it does not
  start a new approval route. Keep the approval history of the original request intact.
- Never change how balances or pay are calculated; use the engine's own refuse/cancel/write paths.
- Multi-company and every tenant: no customer names, no hard-coded leave kinds.

## Standards
- Premium Payobook UI (shared Inter typography, tokens, buttons, drawer/modal components, Lucide icons);
  very easy English, short sentences; works at desktop and 390 px; keyboard focus visible; contrast 4.5:1;
  useful empty/error states.
- **White-label: the word "Odoo" never appears in any label, help, message, email, translation or anything
  else a user can see or receive** (technical identifiers untouched).
- Translations: Vietnamese and Indonesian for every new string (follow the repo's PO loading rules).
- Tests: server tests for cancel, shorten, the permission gate, the lock refusal, balance read-back and the
  message; JS/offline tests in the module's existing style. Bump the module version(s).
- No laptop paths, credentials or customer data in any file.

## Report
`docs/handovers/leavecancel/LEAVECANCEL_REPORT.md`: what you built, where the buttons are, who can use
them, the lock rule as implemented, files and versions, test commands, and what you could not verify.
