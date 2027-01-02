# CLIENTSETUP GUIDED — stage 2: the LEAVE questions

Owner go-ahead 24 December 2026 ("yes start stage 2 leave now"). Route Fable + Codex.
Read first, in this order: `CLIENTSETUP_GUIDED_S1_HANDOVER.md` and `..._S1B_HANDOVER.md` (the pack
contract and every standing rule still bind), then `CLIENTSETUP_GUIDED_S2_FACTS.md` (verified
facts per question, with file:line — trust it, but re-read the code you call), then the ledger.
Worktree `clientsetup-guided-s2`, on top of `3ddd4683d`. Do not commit, push or deploy.

Standing rules, repeated: the word "Odoo" never appears in a user-visible string; very easy
English for someone new to payroll; no customer names in labels, examples or tests; Lucide icons,
no emoji; every new string gets `vi_VN.po` and `id_ID.po` entries; the server decides every
permission; packs use the signed-in administrator's own rights and the owning module's own save
service (`pb.leave.setup`), never a direct write to a leave kind; nothing reaches a setting until
the administrator presses Confirm and save to settings; read back, roll back on mismatch.

## 1. What is in and what is out

| Question | Stage 2 |
|---|---|
| LV-01 country starter lists | Pack `leave_starters` |
| LV-02 kinds of leave | Pack `leave_kinds` |
| LV-13 pay during leave | Pack `leave_pay` |
| LV-04 whole days, half days or hours | Pack `leave_unit` |
| LV-05 days a year and when they are added, with LV-06 waiting months and LV-09's "days run out after N months" as two more columns | Pack `leave_allowance` (one question, LV-05). LV-06 is retired into it |
| LV-07 more leave after longer service | Pack `leave_service_steps` |
| LV-08 most held, take ahead | Pack `leave_limits` |
| LV-03 only HR can enter | Pack `leave_hr_only` |
| LV-10 past dates, tell HR | Pack `leave_past_dates` |
| LV-11 document needed | Pack `leave_document` |
| LV-15 extra checks | Pack `leave_extra_checks` |
| LV-14 | Retired: duplicate of AP-27 (pack `leave_approval`) |
| LV-18 | Retired: duplicate of WF-05 |
| LV-06 | Retired into LV-05 |
| LV-09, LV-12, LV-16, LV-17 | Unchanged old-style questions. Do not touch their behaviour (LV-09: only fix nothing; its run-out column lives in LV-05) |

"Retired" means: not asked in new plans, not counted, never deleted from a plan that already has
an answer (the answer stays readable; the administrator's review says "Now asked under <the
other question's text>"). Use an existing mechanism if one exists (look at how questions are
hidden/deprecated today); otherwise add a small `retired_into` field. A migration must not lose
any stored answer. Old LV-04 answers stored as `day/half/hours` map to `day/half_day/hour` for
display; they are never auto-saved.

## 2. Shared pieces (build first)

**2.1 Per-kind table.** Most packs are "one row per kind of leave, a few typed columns". Build one
base class (for example `LeaveKindPack`) so each pack only declares its columns (key, label, type:
choice / number / yes-no / month / list, real choices read from `pb.leave.setup` at run time,
bounds from the field), how a row maps to `save_kind(id, {...})`, and its extra rules. Rows are the
company's real kinds from the owning service (on and off; show "Switched off" quietly). The client
answers only the rows they care about; a row left untouched is not in the payload and is never
written. The payload holds kind ids; `lines()` prints kind names.

**2.2 Rows that cannot change.** For each row decide at run time, with the owning module's own
rule and words where it has them:
- kind follows a leave policy (policy bound) → row shown as fixed: "This kind follows a leave
  policy. It is changed in Leave policies." (link by the destination's real title);
- a field locked once used (`request_unit`, counted against an allowance) → that cell fixed, with
  the owning module's own sentence;
- a column that only works for a kind that builds up (waiting months, service steps, most held,
  take ahead) on a kind that does not → cell fixed: "Only for leave that builds up."
The client never sees an editable cell that the save would refuse.

**2.3 Shared kinds.** A kind with no company is shared by every company. If another active company
exists that can use the kind and the save would change that kind, hold the row back before any
tick is offered and again at save time, with the existing sentence "This would change approval for
another company too. Check shared leave." reworded once, generally: "This kind of leave is shared
with another company. Change it in Leave set-up." Single-company databases are never blocked.
Reuse the stage 1b helper where it fits; do not weaken it.

**2.4 Asked later.** Use the stage 1b `ready(company)` hook: every per-kind pack is a "Later" item
with "We will ask this after your kinds of leave are chosen." while the company has no kind of
leave at all and no stored answer. `leave_extra_checks` is Later with "We will ask this after leave
approvals are set up." while the company is not on approval paths and has no stored answer.
Same rules as payday (not counted, cannot be answered, server refuses, sign-off not blocked).

**2.5 Snapshot and undo.** Snapshot = the before value of exactly the cells being written (read
through the service). Undo = write those back through `save_kind`, read back. Undo is refused
(plain reason) when a written cell no longer equals what was saved. Where undo cannot fully put
things back, say so BEFORE the save in the row (existing "You cannot undo this change here."
pattern, with the specific sentence below) — never discover it after.

## 3. The packs

Use the facts file for services, fields, labels and bounds. Rules beyond the facts:

- **leave_starters (LV-01)**: payload `{country, keys}` with keys taken from `starter_list`. Offer
  the company's home countries first. Kinds are created switched off. Already-made rows are shown
  as made and are not in the payload. No undo ("The kinds stay, switched off. Remove what you do
  not want in Leave set-up."). The India case that today's adapter refuses: find the real cause;
  if the service itself can do it, do it; if a real blocker remains, hold the draft with the
  service's own words. Replace the old `StarterLeave` adapter mapping.
- **leave_kinds (LV-02)**: payload `{kinds:[{id|False, name, on}]}`. New names create a kind
  (case-insensitive match to an existing name = that kind, never a duplicate). `on: true` for a
  kind whose pay is "Not decided yet" is not offered to the client: the cell says "Decide pay
  first" and points to the pay question; the server refuses it too. Switching a kind off that
  people have already requested: show the owning module's warning as a tick. Undo: created kinds
  are switched off, not deleted (say so before the save); on/off changes are put back. Replace
  the old `Leave` adapter mapping.
- **leave_pay (LV-13)**: columns pay (Paid / Partly paid / Unpaid — never "Not decided yet" as a
  choice), percent paid, who pays, company share. One follow-up at most when a needed part is
  missing (partly paid without a percent; paid without a payer). Enforce the owning rules before
  the client confirms. Show as a plain note in the administrator row when an existing kind is
  changed to Unpaid: the facts file's `unpaid` flag trap — say what it means in screen words
  (do not hide it; record the exact consequence in the ledger after reading the code).
- **leave_unit (LV-04)**: one cell per kind. A kind that builds up cannot be set to hours: the
  pack checks this itself (the service does not when only the unit changes).
- **leave_allowance (LV-05 with LV-06 and run-out months)**: columns: how days are given (Given by
  HR / All at once each year / A share each month), days each year, first month, wait after
  joining (months), days run out after (months, 0 = never). Mandatory acknowledgement tick on the
  administrator row whenever the save turns on or changes a build-up: "From the next nightly run
  this adds leave days to people's balances. Undo stops future days; it does not take back days
  already added." plus, when the kind gives all at once each year: "People get this year's days
  as well. If you also load starting balances, check they are not counted twice." Undo restores
  the settings only and says so. Example ("Try an example"): for one sample person (or a made-up
  joining date when there is none) show what they would get over the next 12 months, computed by
  the owning module's own code in a way that writes nothing; if no such read-only path exists,
  show a plain worked sum and mark it "Estimate".
- **leave_service_steps (LV-07)**: rows of "after N years → total extra days". Wording must make
  clear the highest step reached applies and steps do not add up. The save replaces all steps of
  that kind: snapshot all of them.
- **leave_limits (LV-08)**: most days held (0 = no limit, shown as "No limit"), take ahead yes/no
  (only for "A share each month"). A "borrow up to N days" answer goes to None of these fit.
- **leave_hr_only (LV-03)**, **leave_past_dates (LV-10)**, **leave_document (LV-11)**: tick the
  kinds. LV-10 has a second column "Tell HR" only where past dates are allowed. LV-11 says plainly
  "This reminds the person. It does not stop the request." Fix the LV-06 and LV-10 examples and
  hints that promise things the settings cannot do (request-after-N-months, a day limit, telling
  the manager); anything like that from a client goes to None of these fit.
- **leave_extra_checks (LV-15)**: `unpaid_on`, `payrun_on` through `set_extras`. `long_days` stays
  owned by `leave_approval` (AP-27): show it here read-only ("Set under Who should sign off on
  leave"). `set_extras` writes several values at once: send the untouched ones unchanged and prove
  in a test that AP-27's long-leave value survives.

Review links: each pack's `link()` opens the step and drawer where the setting really is (the
facts file notes today's wrong `allowance` step for LV-05/06/07/08/09/13).

## 4. Tasks

**Task 1 (this run): packs, saving, retirement, migration, tests.** No client or administrator
screen work beyond what the existing generic rendering needs to not crash. Tests per pack: choices
come from the real setting; clean rejects bad cells; untouched rows are not written; fixed rows
are refused server-side; save + read-back; rollback on a forced mismatch; undo and the undo
refusals; shared-kind hold with a second company and no hold in a single-company case; Later;
retired questions keep stored answers; LV-04 old values; allowance tick required server-side;
`set_extras` keeps long-leave. Tests must not depend on demo data.

**Task 2 (next run, do not start):** the per-kind table on the client page and in the
administrator's before/after, translations, examples.

Housekeeping for Task 1: `pb_client_setup` → `19.0.12.0.0`; ledger rows from CS66; do not change
`pb_leave_setup` unless a read-only helper is truly missing (then keep behaviour for existing
callers unchanged, bump its version, and say so). You cannot run database tests in your sandbox;
write them anyway and run every offline check you can. Report in at most 300 words: per pack
done / partly / not done, files, assumptions, anything in the facts file you found to be wrong.

## 5. Task 2 in detail (screens, wording, translations)

Task 1 is built (models/leave_packs.py; ledger CS68 onwards). Do not change saving rules; if a
screen needs a value the pack does not expose, add a read-only helper and say so.

**Client page** (views/answers.xml, static/src/answers_page.js, setup.scss) — follow stage 1's
guided layout exactly (one question, one primary Submit, "Is this right?", Edit, None of these
fit, steering for vague words, "Draft for your administrator"):
- One shared per-kind table control used by every leave pack: one row per kind of leave (name;
  quiet "Switched off" tag), the pack's columns as real controls (choice → the setting's own
  choices; number with unit and bounds; yes/no; month picker; for service steps a small add/remove
  list "After N years → total extra days"). Untouched rows stay untouched and are not sent.
  Fixed rows/cells are shown greyed with their one-line reason (from the pack), never editable.
- Everyday first: show the columns most clients need; put the rest behind one clearly named
  expander on the same page (for leave_allowance: wait after joining, days run out). No extra
  steps, tabs or drawers.
- Many kinds: the table must stay usable with 15 kinds (sticky header, no horizontal scroll at
  desktop width). At phone width (≤ 500 px) each kind becomes a stacked card.
- leave_starters: pick a country (home countries first), then tick the ready-made kinds; already
  made ones shown as made. leave_kinds: the list of kinds with an on/off control and "Add a kind
  of leave"; "Decide pay first" cell where the pack says so, linking to the pay question.
- "Is this right?" reads back in sentences per kind (from the pack's lines), not a raw table dump.
- "Later" items use the stage 1b look with the pack's sentence.
- Retired questions never appear for new plans; an old answer is shown read-only with "Now asked
  under <question>".

**Administrator review** (static/src/review.js, review.xml): Before / After per kind, only the
cells being changed; fixed and held-back reasons in the pack's words; the acknowledgement tick
(with the resolved first month) wherever the pack demands one; "Try an example" for
leave_allowance; the "cannot be undone here" sentence BEFORE the save where the pack says so;
Open in settings lands on the right step/drawer.

**Wording**: very easy English for someone new to payroll; short sentences; a generic example
under each question that matches what the setting can really do; never the word "Odoo"; no
customer names. Every new or changed user-visible string (Task 1's included) gets `vi_VN.po` and
`id_ID.po` entries with matching placeholders; QWeb strings must be translatable. The existing
test `TestSetupAnswers.test_t19_localized_question_help_and_columns` fails after Task 1 — make it
pass by adding the translations, not by weakening it.

**Tests**: extend tests/test_guided_client.py for the table (render with real kinds, untouched
rows not posted, fixed cell cannot be posted, Later, retired), and static/tests/review.test.js
where it covers the review row. Bump the `answers_page.js?v=` label. Ledger rows for decisions.
Report in at most 300 words.
