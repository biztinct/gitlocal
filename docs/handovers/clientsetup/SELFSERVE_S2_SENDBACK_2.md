# SELFSERVE S2 — send-back 2 (task 3, usual choices)

Independent review (code reading) of the task 3 delivery: NOT READY, four must-fix. Security held:
no way found for a contact to reach another company, a question outside their plan, a hidden or
retired question, or a `private_current` reading. Fix the items below, each with a test that fails
without the fix. Report under "Send-back 2" in `SELFSERVE_S2_REPORT.md`. The real test results are
at the end of this file.

## Must fix

M1. **Kept approval paths appear as "No change" drafts in the requirements document**
(`models/review.py` around 900, `models/document.py` 121-165). `_form_lines` no longer skips a
kept route when `usual_route` is set; only `_review_lines` replaces its text and status. In
`_document`, `client_match` calls `ApprovalRoute.equal`, which is always False for `mode: keep`,
so the row becomes `draft`. A client who keeps all approval paths gets one line per path in the
requirements page and the Word file ("Who should sign off on…? No change", "Draft in: Approval
Matrix") while the review says "Already set this way". Before this change these lines were left
out. Fix: leave kept routes out of the document as before (`document=True`).

M2. **Most leave questions can hardly ever offer a usual choice** (`models/leave_packs.py` around
374 and 305). `current()` returns every cell of every kind of leave, including locked ones;
`clean()` refuses any locked cell; the error is swallowed; the question drops to "Your answers".
LV-10 fails when any kind disallows past dates (the field default); LV-05, LV-07, LV-08 fail when
any kind does not build up (LV-08 also needs every kind monthly); LV-13 fails when any kind has
pay undecided; one kind bound to a leave policy fails every per-kind question. Fix: a usual-choice
reader on the leave kind packs that leaves out locked cells and rows left empty. Test with one
monthly kind and one uncounted kind.

M3. **Four "current setting" questions never work for a client contact** (`models/time_packs.py`
888-898, `models/pay_packs.py` 286): AT-05, WF-24 and PY-12 need `base.group_system` on the
signed-in user and OP-16 needs the payroll manager group, so the contact always gets nothing
while an administrator sees the card. Decision: do not widen who may read these. Give each a
declared choice equal to the product's standard (with the neutral line of S4); where there is no
clear standard, move the question to `own`.

M4. **Every answers page load works out every usual choice** (`controllers/answers.py` around
364): an estimated 10–20 queries for each of about 57 approval paths, several `get_kind` calls per
kind of leave per leave pack, and a savepoint per question, on every load and again after every
keep, whichever topic is open. Fix: work out a usual choice only for questions that are still
open; load the shared things (route bindings, roles, holders, kinds of leave) once per request;
no savepoint where nothing can write. Add a query-count test on a company with ten kinds of leave
and every approval path in the plan: the usual choices may add at most 150 queries to one page
load. Say the measured number in the report comment of the test.

## Should fix

S1. **A kept route can get stuck** (`models/review.py` 500-505, `models/approval_page.py` 264):
when the route changes later the review row is read-only, says "Changed since this answer" and
has no send-back, and the client cannot keep the new route because `value == answer.value` skips
the line. When the version differs: offer the usual choice again to the client, and give the
administrator the send-back button.

S2. **Staff keeps are credited to the client** (`static/src/review.xml` 71, 89, 186,
`models/usual.py` 67). Staff may keep a usual choice only when the plan is in analyst mode
(return nothing otherwise). The review line says "The client kept the usual choice" only when a
client contact pressed it; for our analyst it says "The usual choice was kept."

S3. **AP-27 (leave approval)** (`models/packs.py` around 1890): the table's route has conditions,
`_route_steps` returns None for those, and `usual_values` stops when a route exists. If that is
right the question has no usual choice on a new site: move it to `own` and correct the table,
unless a valid choice can be produced.

S4. **A declared choice can differ from what is set now while the button says "Keep".** For every
declared choice (source b) whose pack does not show the current setting (WS-16, WS-17, IN-07,
OP-02 and the four of M3), add one line under the card: "This may differ from what is set now."

S5. **Sending the whole approvals table loses the mark**: lines the client left untouched are
saved as `keep` without `usual_kept` and without the frozen route, and missing routes are saved
as manager proposals without the mark. Where the line sent equals the usual choice that was
shown, store it exactly as a single "Keep the usual choice" press would.

S6. **Written and declared answers** (all 36 were read):
- Move to `own` (no honest usual answer): OP-06 (the question itself says Payobook does not do
  this yet), PE-08 (covers two details only), PE-10 (work permit only), WS-08 (assumes a work
  sign-in is connected), WS-13 (it gives consent to support access: consent must be a deliberate
  answer and must never be inside "Keep all").
- Rewrite: OP-03 ("Meeting minutes: 1440", "Repeat interval: Once" are not easy English), PE-13
  (answers joining only; the question also asks about moving and leaving — complete it or move
  it), PY-11 ("Earlier pay rise / Separate pay adjustment" reads as labels: write a sentence),
  LE-11 (500 is the product standard but reads as a real limit: say "Up to 500 a morning. Most
  companies never reach it.").
- Rule for "Keep all": a question whose answer gives a consent or a permission is never included.

S7. **Small things**
- Adding only a note to a kept answer must not clear the mark (the value did not change); on a
  route it must not drop the frozen text.
- A single keep that fails says what went wrong, not "Kept 0 usual choices."
- A retry after a lost reply (the first press worked) is a success, not "could not keep".
- "Keep all usual choices (1)" → "Keep the usual choice (1 question)" or leave the topic button
  out when there is one.
- The frozen route text shows in the client's language in the administrator's review: render it
  in the reader's language when the route is unchanged; otherwise keep the frozen text.

## Tests missing (add them)

A portal contact keeping a source-a choice (today those tests run as staff) · one leave pack ·
the requirements document after keeping a route · "Keep all" on approval paths · re-keeping a
route after it changed · a crafted id from outside the contact's plan and from another company ·
a stale revision · staff keeping in client mode · file fill clearing the mark, a note not clearing
it · the query count (M4). `test_current_snapshot_match_then_admin_apply` skips itself when yearly
claim limits are not available: it is the only test that keeps a source-a setting and then
applies it, so make it run on every base (pick a pack that always exists).

## Real test run (local copy)

The full run on the task 3 delivery was stopped after 30 minutes and 280 tests: **M4 is
measured**. On the local demo company every `GET /client-setup/answers?question=N` took about
6.5 seconds and 4,100 queries (before task 3: about 75 queries for `/client-setup`). The browser
test `TestGuidedClient.test_company_client_browser_layout` timed out because of it. No other
failure was seen in those 280 tests. The rest of the run follows after this fix round.

