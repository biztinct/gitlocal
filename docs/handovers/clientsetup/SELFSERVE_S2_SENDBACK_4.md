# SELFSERVE S2 — send-back 4 (client applying: independent security review)

Result: NOT READY, three must-fix. What held: a portal contact found no way past main-contact
only, own plan, left-out / hidden / retired questions, live site, analyst mode, `team` mode, the
sensitivity class, `shared` packs, unchecked answers, revision, exact ticks; the value cannot be
altered in the apply request; direct `write` / `create` / `default_*` cannot set the three mode
fields; the contact cannot choose who is used; the context is rebuilt clean; the administrator is
re-checked inside the savepoint; CSRF on; the allowlist entry is exact and POST-only;
`pressed_by` is reachable only through underscore methods; `Pack.apply` guards unchanged.

Fix every item, each with a test that fails without the fix and that asserts BOTH the refusal
and that nothing was written. Report under "Send-back 4".

## Must fix

M1. **A Client Set-up Manager who is not an administrator can apply settings with the
administrator's rights.** `models/plan.py` 435 (`main`), 428 (`mode`), 440 (`contact`), 453
(`send_invitations`) need only `_can_manage_plan()`, and none clears or re-authorises
`apply_mode`. Once an administrator has set `all`: `change_plan('contact', …own address…)` →
`change_plan('main', id)` (→ `mode` client, `assign` topics if needed) → `send_invitations()` →
sign in as that contact → POST the apply route. That reaches pay, approvals and access packs,
which the released review refuses to managers.
Fix: the permission is given to one person. Store the main contact at the time the administrator
chose the mode (`apply_contact_id`) and check it in the door. **Any** change of the main contact
or of the plan's `mode`, by anyone, sets `apply_mode` back to `team` and clears the three fields;
the Plan page then tells administrators: "Client applying was switched off because the main
contact changed. Choose it again." (or "…because who answers changed").

M2. **Staff names and their current working weeks leak to the contact, even in `everyday`
mode.** `models/client_apply.py` 64-68 returns `compare()['before_lines']`; for `week_people`
that is `EmployeeRows.before_lines` → `lines` → `_previous` (`models/roster_people.py` 305, 460),
listing each employee's name and earlier week; `late_groups` leaks the same way in `all` mode
(522). The released code forbids exactly this (`roster_people.py` 313; `_pack_client_view` uses
`client_lines`). No Apply is needed: answer WF-04 for one department, then open the question
page. Fix: the card is built only from what the released client view may show (`client_lines`,
`client_extra_lines`); no "now" side at all for these packs.

M3. **`people_scope` (CO-09) lets company A's contact change access in company B.** It is
declared `access` and not `shared`, but writes one visibility row per user
(`models/people_packs.py` 706); `_permission_issue` (617-630) widens `allowed_company_ids` to
every affected company and tests the administrator's rights there; the tick text (666) names
company B to the contact. Fix: treat it as `shared` (our team when the database has more than one
active company) and, in any case, refuse at the client door when the change reaches beyond the
plan's company.

## Should fix

S1. **Bind what was shown.** The door compares the answer revision and tick codes only
(`client_apply.py` 152, 174-177); the administrator's path also binds the current value, the tick
wording and `revision_key` (`models/review.py` 1147). If an administrator changes the setting
after the page loaded, the contact silently overwrites it, and a tick that read "1 person" can now
mean 300. Send a server-made hash of now, new, ticks (text included) and `revision_key` with the
card; compare it under the lock; on a mismatch: "This changed while you were reading. Read it
again." and show the fresh card.

S2. **Private packs stay with our team.** `private_current` hides only the "now" side; ticks and
reasons still reveal private facts (`people_packs.py` 644 "This would give X more access",
`hiring_packs.py` 191 switched-off countries, `PayAI.issue`). Rule: a pack with `private_current`
is `team` at the client door, whatever its declared class. Update the table and the check script.

S3. **The status line.** `client_apply.py` 103-105 prints "On your site · date · name" for any
row with `applied_by`, including rows an administrator applied in `team` mode, and to contacts
who are not the main contact; it also breaks the released "no progress indicator" rule for
private packs (`models/answers.py` 691). Show the line only for rows applied through the client
door, only to the main contact, never for a private pack; rows our administrator applied show to
contacts exactly what the released version showed.

S4. **A regression for administrators.** `review.py` around 1570 re-raises a `UserError` whenever
`_confirmation_block` is true, which is always the case for an unchecked plain answer accepted on
its own; a failed save there used to record "Could not save" with cleaned text; now the raw error
escapes and the request rolls back. Run the confirmation check before the `try`, as released.

S5. **Classes to change** (risky direction):
- `approval_route` with the answer "nobody checks" on a route that releases money or pay
  (`approval_route.py` 846): refused at the client door in every mode ("The Payobook team needs
  to help with this one."). Other route changes stay `approvals`.
- `days_off` → `pay` (planned shifts become holiday shifts; payroll counts paid holidays from it:
  `roster_packs.py` 725).
- `shifts` → `pay` (unpaid breaks and paid hours; re-syncs draft rule sets: `packs.py` 1178).
- `review_scores` → `pay` ("the score used for pay reviews", `setup_packs.py` 1036).
- `review_date` → `access` (when staff can see reviews, `setup_packs.py` 1039).
- `company_details`: a change of country (CO-02, `company_packs.py` 426) is refused at the client
  door; the other details stay `everyday`.
- `leave_past_dates` stays `everyday`.

S6. **Small things**
- When the setting already matches, do not record "Applied by the client" (nothing was written):
  show "This is already set on your site." and leave the row as the review's own "already set".
- `client_apply.py` 188 turns `IntegrityError` and concurrency errors into a refusal: let
  serialisation failures propagate so the normal retry happens; refuse only on real errors.
- In client mode an answer last changed by our staff must be checked by the client before it can
  be applied through the client door (use the existing "waiting for the client to check" state);
  seeing only the panel is not enough.

## Missing tests (add all)

A manager swapping the main contact or the mode while applying is on · the "now" text for
`week_people` and `late_groups` (use the real packs, not a patched leave pack) · `people_scope`
with a staff member in two companies · a setting or a tick text that changes after the page
loaded · administrator-applied rows as seen by contacts, in `team` mode and for private packs ·
failure of an individually accepted plain answer in the review · a real `shared` pack with two
companies end to end (not a patched flag) · a real apply through the client door for at least one
pack of each class and each pack family (roster, time, pay rows, claims, hiring, company,
approvals route, people) · "nothing written" assertions on every refusal test that today checks
only the message (non-main contact, foreign answer, live, analyst, `team` mode, unchecked, stale
revision).
