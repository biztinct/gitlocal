# SELFSERVE S3 — send-back 10 (after send-back 9, snapshot `1baa4a1e5`)

Review 6 of the send-back 9 round: most items done and confirmed (rule 1, rule 2, partial
checks cannot be signed, a month's own rate does not hide an override, real differences still
fail, bundles, translations, C1–C3). NOT READY for four faults. Do M1–M4 and S1–S6, nothing
else. The people view for the main contact and for the Payroll topic owner in client mode
stays as handover 4.2 says (it is their own company's pay); no change there.

## Must fix

M1. **A month saved as plain values now fails for everyone (new in send-back 9).**
`pay_scheme.py` ~365-370 marks a month `unavailable` when its column has no formula,
`for_month` (~414) turns that into `state='needs'`, `pay_compare.py` ~77 makes it an error, and
lines with errors refuse notes (`pay_replay.py` ~417). Case: December has formulas, October
has the same correct amounts pasted as values → October 0 of 14 (was 14 of 14), with no way to
clear it except leaving the month out. Second route: December's Tax formula unsupported,
October's Tax typed, the fitter proposes 10% (14 of 14) and the reviewer accepts → December
14 of 14, October 0 of 14, because `accept` (`pay_draft.py` ~243-262) never clears
`unavailable`.
Fix: "this month's column has no formula" is information, not an error. Replay that month
with the newest month's rule (or the accepted rule); where every person-month matches, the
month is fine and the page says once, quietly, "October 2026 had typed amounts in Tax; they
match the rule." Where amounts differ, those person-months are ordinary differences (notes
allowed), with "Your file used typed amounts that month." Tests: both routes above, plus a
values-only month with one person different.

M2. **"Sign off again" can be refused for good.** `pay_sign.py` ~28-30 marks the sign-off
changed when the file list changes; ~97-101 then refuses when rules and month equal an
earlier sign-off whose scheme still exists. Case: sign December, remove the file, upload a
corrected one with the same layout and rules, rebuild, check → "Changed since sign-off" with
the button, and every press answers "already signed off"; the client card never returns to
signed. Fix: when the rules and the latest month equal the existing signed scheme, do not
create a second scheme: refresh the sign-off record (files, who, when, checklist) against the
SAME scheme and say "Signed off again. The pay scheme did not need to change." Only when the
rules differ is a new draft scheme created, as now. Test both.

M3. **Two other import screens still change on every site (rule 4, send-back 9 A1).**
`pay_sign.py` ~145-166: `_active_default` overwrites `default_config_id` in the multi-sheet
and formula import wizards. Delete `_active_default`, `SheetImport` and `FormulaImport`
entirely, and change `test_sign_only_once…` so that it asserts the parent's behaviour is
untouched for those two wizards (same default as without this module's code path).

M4. **Money columns labelled percentage, hours or count; sign-off copies that into the scheme
(send-back 9 A2).** `pay_scheme.py` ~28-40 tests words in the heading before the pay role;
`pay_draft.py` ~164 writes it. "Insurance 8%", "Overtime 150%", "Overtime rate" → percentage;
"Lương làm thêm giờ" → hours; "Jumlah gaji", "Jumlah potongan" → integer. The engine multiplies
a percentage-format amount by 100 on a payslip, and the check's tolerance drops to 0.00015.
Fix: decide by role first. A column whose role is an earning, a deduction, net, employer cost,
or a total of such columns is money, whatever its heading says, unless the reviewer chose
"hours" or "a rate" for it on the page. A heading decides only for columns with no pay role
(inputs such as "Hours worked", "Days", "Rate %"). The cell's own number format may confirm
but never overrides the role. Apply the same rule after `arithmetic_roles` changes a role.
Tests: the six headings above as deductions / earnings / totals → money; "Overtime hours" as
an input → hours; "Tax rate %" as an input → percentage.

## Should fix

S1. **A sign-off stays "valid" after its evidence is withdrawn.** `_pay_signed`
(`pay_sign.py` ~29-33) compares only files, rules and latest month. Sign with two noted
exceptions, press "Remove the exception" → people to check again, but no "Changed since
sign-off" and the client card still says signed. Bringing back a left-out older month does
the same. Fix: the sign-off is current only while the checklist is still ready AND the set of
included months is the one that was signed.
S2. **A note survives a changed difference (rule 6).** `pay_replay.py` ~243-247 keeps the note
on a typed row after any accepted fix. Typed 2,000,000 against 2,400,000 is noted; a cap makes
the rule's amount 1,600,000; the note stays. Keep a note only when the person-month's
difference is unchanged, or changed by less than the rounding unit; otherwise it goes back to
"to look at" with "The difference changed after a rule change. Please check the note again."
S3. **Rounding in an older month only (send-back 9 A7).** Newest month rounded → fix offered;
only an older month rounded → "unknown", no fix (`pay_compare.py` ~209-210 looks forward from
the first gap only). Look in both directions: offer "Rounded until <month>" as well as
"Rounded from <month>".
S4. **Tolerance cap.** `pay_compare.py` ~27 dropped `min(1, rounding)`. With a currency rounding
of 1,000 a 1,500 gap in a 1,197,200 net passes. Restore the cap: tolerance never above 1
currency unit (and never above half the rounding unit when that is smaller).
S5. The contact is offered "Check pay again" before any draft exists
(`pay_client.py` ~116-125). Contacts cannot do that: show "Your Payobook team is reading your
pay files." until a check exists.
S6. Plurals and bare counts: "· 1 notes" → "1 note"; "1 months checked" → "1 month checked";
saved notes ending in a bare "· 1" → say what the number is ("1 person"). Go through every
count string on the administrator's page and the client card once, in the three languages.

## Also
- Contact-visible suggested rules can show a shared rate, limit or constant ("800,000 — yes,
  that is right"). That is a company-wide figure, not a person's pay, so it stays; but confirm
  in a test that a value is shown to a contact only when it passed the rule-2 evidence test
  (same value for every matched person, at least 10).
- The report's "a timed fitter case retried once on several runs": name the case in the
  report. If any plain test depends on wall-clock time, give it a deterministic budget
  (iterations, not seconds) so a busy machine cannot fail it.

## Stop
Run the plain tests and the Node screen cases, add a "Send-back 10" section to
`SELFSERVE_S3_REPORT.md`, then STOP. No commit, push, deploy or agents. Never the word "Odoo"
in anything a user can read; every new or changed user-visible string gets its Vietnamese and
Indonesian entry.
