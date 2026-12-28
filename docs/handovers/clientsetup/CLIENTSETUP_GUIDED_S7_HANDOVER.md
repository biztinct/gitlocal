# CLIENTSETUP GUIDED — stage 7: CLAIMS AND TRAVEL

Owner instruction 25 December 2026: finish every remaining stage, then ask before release.
Read first: the S1–S5 handovers (pack contract and standing rules — the "Standing rules, repeated"
paragraph of the S5 handover binds here word for word), then `CLIENTSETUP_GUIDED_S7_FACTS.md`
(facts with file:line; its section 7 lists what was not verified), then the ledger.
Do not commit, push or deploy. Do not start other agents.

## 1. Decisions (study recommendations taken under the owner's "continue" instruction)

Q1 yearly limits: the client picks the year; suggest next year in November and December. Q2 a
limit in another currency is refused with a plain sentence, never converted. Q3/EX-01 (kinds of
expense) is NOT built in this stage — it needs a new settings list; it stays a note with the
corrected link. Q4/Q5/EX-06 (daily travel allowance) is NOT built in this stage (highest money
risk, whole days only); stays a note with the corrected link and a reworded example. Q6 receipts
stay always required: EX-04 says so and stays a to-do. Q7 untouched. Q8 untouched (reported to
the owner as a separate product question).

## 2. What to build (facts §3 is the design)

| Task | Contents |
|---|---|
| 1 | Clean-up (facts §6 row 1): fix links (facts 4.2), reword (facts 4.1), retire EX-08 into AP-62 with a note naming AP-11 and AP-63, hide NS-09 and NS-10 from clients (kept for the administrator), question bank, check scripts, migration. **P1**: `claim_payment` (EX-07) and `claim_over_limit` (EX-03) through `claims_pay_save` with one key each; ticks per facts §3 (with real counts; the service's own waiting words); remove the old `ClaimPayment` adapter mapping. **P2a** `trip_cost_types` (EX-05) with a small save/undo service in `pb_business_trip` (model rights of the caller, refuses duplicate names and switching off the last one; with another company present, rename and switch-off are fixed and adding needs the tick "Every company here uses this list."). **P2b** `claim_year_limits` (EX-02): everybody rows only, company currency only (stored with the amount; refuse if the company currency changed before Confirm), with a small save/undo service in the owning module that reuses a switched-off row; person rows and other-currency rows shown fixed; ticks with real counts. "Asked later" per facts §3. |
| 2 | Screens on the client page and administrator review (reuse the per-row table), translations, client-page and HOOT tests. |

Tests for every pack: choices from the real setting; clean refuses with a plain sentence; save +
read back; rollback on forced mismatch; undo and refusals; ticks required server-side; an
administrator who is not the superuser; an analyst can open the review; a second company
untouched (or correctly shown as sharing the list); old stored answers readable. New services
get their own tests in their modules, with version bumps.

Housekeeping as in S5. Stop after each task and report in at most 250 words.

## 3. Upgrade and recovery, 19.0.17.16.0

Only upgrades from versions below 19.0.11 start the conversion. Later test
versions already use the new headings. The post step marks the work as needed.
The end step checks signed comparisons before converting answers and suggestions.
A stale comparison or a failed sign-again notice does not delay the upgrade.
If the upgrade is interrupted, startup checks for the saved list of approval
questions and tries the notices before removing the list. Conversion restores
the original dates and authors for answers, decisions and suggestions.

Keep the state, revision, note and decision when the answer means the same
thing. Convert the administrator's saved copy too. Show the correction first
and keep the client's words below it. If the saved copy cannot be converted,
show it with the original headings and let the administrator send it back.
Before the company goes live, reopen an undecided answer only if it cannot be
converted, table columns changed meaning, or the question now covers fewer
requests. An unavailable app leaves the original answer readable.

Each failed record stays unchanged. After three failed starts, recovery stops
and logs the problem. Every module upgrade resets the count and restarts
unfinished work. Check the failed records before upgrading.
A completed upgrade does no further work at startup. A change of language
does not affect a table save. If the English headings change, refresh the page.

Guided forms keep the client's note separate from requests and suggested
wording. Existing notes are read-only and stay visible when a file suggestion
is accepted. Use the request box or Let's talk about this one to add details.
When the client leaves words, an administrator must check the answer even
if the settings match.

Use the current correction for calendar suggestions, worked examples and
checks that depend on an answer. Keep the client's own entry on the form.
An earlier answer kept only for reference cannot override today's answer.
A changed draft supplies its own answers to other questions. A correction
applies when the stored answer is identical to its original or the two
answers match after cleaning. A refusal follows the same role through
skipped questions and discussions. A different role, a new note or a new
file starts a fresh draft. If a client is saving at the same time, record
the answer revision at refusal. Finish clearing copied corrections on
review without rejecting later client edits.

Record a correction only when an administrator accepts a different answer.
Keep it through Save, Undo and later changes in Settings. On guided forms,
when a client adds details, attaches a file or confirms the same answer
again, show the correction for a fresh check. Compare the original answer with the confirmed
answer after both have been cleaned. Keep the original through draft edits.
A different confirmed guided answer or a rejection ends the correction.
Plain forms save automatically. Hide a correction while that value differs,
then show it again if the original returns before the next decision.
An unreadable old answer can never match a blank form. When either side
of a corrected answer cannot be converted, show “Earlier correction” until
the next decision, even after more edits. If a decision is missing,
recover an older correction only when its original answer can be verified.
Identical stored answers prove an unchanged original even when the old
format cannot be read. The upgrade log names questions
that still need a manual check. Keep earlier corrections visible even when
the client chooses to leave settings unchanged.

Include earlier answers where the client attached only a file and the administrator
chose the value. Accepting a file suggestion clears the old reading. Keep
unsent words only if they are newer than the last update to the suggestion
or have no recorded time. Matching suggestions leave saved decisions and revisions untouched.

On plain questions, show the source file or workbook until the client saves
the answer. Staff edits keep the warning and name staff as the source
when the value changes. A note, supporting file, skip or restore preserves
a matching saved decision or pending approval. Compare the value that would
be saved, including any correction that still applies, and only the files
present at the time of the decision. This also applies when a client saves
the same value again. Show staff warnings only to reviewers. The client's
document and Word download show the form and the person who answered.
For an unchecked import, an administrator uses **Check the draft**, **Accept**, then **Save this setting**.
Exclude these rows from group saves even after acceptance. Older workbooks
may have no recorded filename. Guided answers still need client confirmation.
Check the source again on every save, including group saves.
Filling blank boxes, matching names and saving only changed
rows do not count as edits. Earlier answers show the original question and
any correction separately, without a settings comparison.

**Release note** After a rollback to the released files, converted shift breaks read as 0 until the next upgrade.

Check the live shift example on the isolated copy. A missing break means zero
minutes. A blank break still needs an answer. Verify the live answers, three
file suggestions, old titles, sign-again notice and administrator corrections
in the database and browser. Check Undo with both company and personal limits.
The expense app records which limit applied when each claim was sent. If an
older claim lacks reliable evidence, Undo counts it and explains why.

## 4. Local names checked in review round 17

Checked assignments, arguments and loop targets in every function in the five
files below. Only one change of meaning affected later rows. In
`review._form_lines`, `proposed` held the file suggestions for all answers.
The restricted row replaced that lookup with display lines. Those lines now
use `proposed_lines`.

Other names separated or made consistent during the check

| File | Function | Previous uses |
| --- | --- | --- |
| review.py | _form_lines | `original` held a question and text. `source` held an answer and a pay date note. |
| review.py | _review_later | `history` held records and display items. |
| answers.py | _change_pack_answer | `previous` held an answer value and a request record. |
| reading.py | _merge_reading | `target` held a key and a question. `values` held cells and fields to save. `missing` could be an empty answer or a yes/no result. |
| document.py | _document | `target` held a settings link and a question. |
| released_upgrade.py | _answer | `history` could hold a question or a yes/no result. |

The following changes of type are intentional. An optional value may be
empty until a lookup succeeds. Input checks also turn raw input into a
known type. None replaces a lookup needed by a later row.

| File | Functions and names |
| --- | --- |
| review.py | _pay_link `direct` and _review_later `link` are optional links. _pack_review_details `reason`, `blocked`, `current`, _form_lines `reason`, _apply_pack `reason` and change_review `reason` hold optional results. change_review `matches` holds an optional pair and `accepted` converts one confirmation to a list. _undo_pack `history` holds optional details. |
| answers.py | _write_revision `base` and _pack_client_view `before` are optional values. _change_pack_answer `active` is an optional step. _pass_question `name` becomes text. |
| reading.py | _read_pack_words `reply` and _read_collection `result` can become empty on failure. _read_collection `current`, _merge_reading `target`, `area` and `guided_question` are optional records. _merge_reading checks `target_key`, `raw` and `suggestion` before use. |
| document.py | _document `row` can be missing. _change_document `statement` becomes text. |
| released_upgrade.py | _answer `value`, `converted` and _suggestion `value` are optional answers. _recover_prior `current` and `base` are an optional decision and original value. |
