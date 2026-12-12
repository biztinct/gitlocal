# INBOX-BULK-BANK — approve many bank-detail requests at once (owner request 2026-11-21)

Owner, on sudima's Approvals inbox (358 "Bank account · <name>" requests, kind "Bank details
from Records and Updates", all from one upload on 18 Nov, all waiting for him as the second
person): "How can I approve all." Today he cannot: the tick boxes are dead for this kind.

## Verified facts (do not re-derive; confirm line numbers at `origin/19.1`)
- `pb_approval_config/models/inbox_facade.py`: `MAX_BULK = 50` (l.58); `_can_bulk` (l.539)
  refuses when `process.money` ("Money leaves the company with this one…") or not
  `process.bulk_ok`; `decide_many` (l.1289) re-asks `_can_bulk`, one savepoint per request,
  goes through the engine's own `decide`.
- `pb_approval_config/static/src/js/inbox.js` (~l.167 "Approve selected" state) and
  `static/src/xml/inbox.xml` (l.254 button; "Select all on this page that I can approve (%s)").
- `biz_approval_workflow/models/process.py`: `bulk_ok`, `money`, constraint
  `_check_bulk_not_money`, `BULK_DEFAULT_KEYS`, one-time seeding with a marker parameter.
- Live sudima: process key `records_bank`, `money = true`, `bulk_ok` empty, 358 pending.
- `bulk_ok` has no on-screen switch today (only data files) — R13 gap, close it here.
- Tests precedent: `pb_approval_config/tests/test_wdgap_qf1_bulk.py`.

## Architect decision
Bank-detail requests do not themselves move money; they are sensitive. So: keep the rule
"money processes are never approved together" for real payments (fund payments, loans, retro,
pay run release …) and add a middle tier **"sensitive — several at once only after an extra
confirmation"**.
1. `biz_approval_workflow` process: new boolean `bulk_confirm` ("Several at once, with an extra
   confirmation"). Allowed together with `money` ONLY for keys in a short code list
   `BULK_CONFIRM_KEYS` (start: `records_bank` and the other bank-DETAIL change kinds you find —
   list them in the report; never a kind that releases a payment). Generic module: no
   "Payobook" in it. Default OFF on install/upgrade for every row (silent upgrade), then
   switched ON for `BULK_CONFIRM_KEYS` once via a marker-guarded migration (same pattern as
   `bulk_ok`), because the owner asked for exactly this.
2. `_can_bulk`: a `bulk_confirm` process passes the money/bulk_ok gates; every other check
   (my turn, pending, not stuck, independence safeguard) unchanged. Card payload gains
   `bulk_confirm: true`.
3. Inbox screen: ticking works for these cards. New control beside "Select all on this page…":
   **"Select all N that I can approve"** across the whole current filter (server returns the
   ids it would allow, capped at 1,000). "Approve selected" then runs in chunks of ≤ 50
   through `decide_many` with a progress line ("120 of 358 approved"), stoppable; failures
   listed at the end exactly as today.
4. Extra confirmation when any ticked request is `bulk_confirm`: a dialog stating the count,
   the kind, how many are "in another person's name" (reuse S2-C/BL4 data; count only), a
   plain warning ("Pay will be sent to these accounts"), a "Review the list" link (filter stays),
   and a required tick "I have checked these bank details" before the button enables.
   Server-side: `decide_many` requires `confirmed=True` for such requests and refuses otherwise
   (direct call test). Audit: each request's history records "approved together with N others"
   (the existing bulk key is fine if it already says so).
5. R13 screen twin: in Workflows / approval setup for a kind (where the route is edited — find
   the right card), show "Can be approved several at once" as a switch: off / on / "on, with an
   extra confirmation"; disabled with the reason for payment kinds. Tenant administrators only.
6. vi/id strings (PO gate: 3 things an entry needs; check stored values). Lucide icons, no
   emoji, no gradients, locked palette. Design mandate (verbatim): "extreme WOW, best in class".
7. If a Learn lesson shows the inbox tick boxes, update it (lessons follow screen changes).

Non-goals: no change to who may approve, to routes, to what approval does to the bank account,
to bank files; do NOT approve anything on any live site yourself — the owner presses the button.

## Tests (number them in the report)
1 bank-detail card tickable, payment kind still refused (screen + direct call); 2 confirm
dialog required, direct `decide_many` without `confirmed` refused; 3 "Select all N" over a
filter of 120 → chunks, progress, all approved, each bank account becomes the approved one
exactly as a single approval does (compare one single vs one bulk row field-by-field);
4 independence safeguard still excludes my own request; 5 one failure in a chunk does not stop
the rest; 6 silent upgrade on a copy: no request changes state, no mail, no job; 7 the switch
on screen (admin only, payment kinds disabled); 8 a hidden copy of sudima (jobs + mail off
first, `datistemplate=false` before `dropdb --force`): as the real approver's seat, approve all
358 → counts before/after, joining checklist "bank missing" count before/after, three payslips
identical; 9 vi/id PO gate, forbidden-word grep, console clean, 390 px.

## Deploy (owner standing approval: go live when ready, no approval question)
Branch `inbox-bulk-bank` from a fresh `origin/19.1` in a worktree. Method and every
non-negotiable exactly as `FS_BATCH2_DEPLOY_HANDOVER.md` + `FS11_FS12_HANDOVER.md` "Deploy"
(same folder, main checkout, untracked — read there) and `FORMSTUDIO_LEDGER.md` lessons:
databases `payobook`, `payobook_template`, `p0clone`, `rize`, `sudima` ONLY (never `abm`); one
addons dir; clean staging; per-module scoped `rsync -a --delete` (never the addons root);
`git archive` from the pushed commit; never vendored standard addons; never roll a module back;
never over another deployer's open START (respect `/tmp/payobook-studio-deploy.lock`); backups
×5; START then ALWAYS a closing DONE/FAILED/HELD line in `/opt/deploy-notes.md`; re-read the
notes for a HOLD line right before stopping the service; 15 minutes with no signed-in activity
on rize AND payobook AND (this time) sudima — the owner is using sudima's inbox, so wait until
he is quiet; never leave the service stopped; hashes + `latest_version` ×5; asset purge +
`web.assets.version`; jobs = snapshot (payobook job 156 and template jobs stay OFF); rehearse
on copies with the LIVE installed module set and open the inbox, /my, My Leave there first and
again right after the restart ×5; `pkill -f` patterns bracketed. White-label: the word "Odoo"
never in anything an end user can see (UI, emails, files, file names, .po msgstr). No
credentials anywhere; counts only, never names or account numbers (last 4 at most); never open
or commit `RIZE/`, `SUDIMA/`, `outputs/`; explicit-path staging, no stash, no force-push; scope
tests with `--test-tags`; bounded polls in one command; never end a turn on "waiting".
Usage-limit error mid-deploy: finish the database you are on, START the service, close the
notes, PAUSED at the top of the report. Trailer
`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Report — `docs/handovers/formstudio/INBOX_BULK_BANK_REPORT.md` (commit + push 19.1)
Results per test, the kinds switched on, exact click path for the owner, gotchas. Final message
under 200 words, plain simple English, screen words only (no code names, paths or ticket codes).
