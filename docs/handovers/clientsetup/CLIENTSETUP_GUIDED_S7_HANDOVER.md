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

## 3. Upgrade and recovery, 19.0.17.8.0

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

Record a correction only when an administrator accepts a different answer.
Keep it through Save, Undo and later changes in Settings. When a client
adds details, attaches a file or confirms the same answer again, show the
correction for a fresh check. A new client value replaces it. Include earlier
answers where the client attached only a file and the administrator chose
the value. Accepting a file suggestion replaces any unsaved reading.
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
