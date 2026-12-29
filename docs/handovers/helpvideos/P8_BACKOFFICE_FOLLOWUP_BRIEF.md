# HELPVIDEOS round 8: follow-up to the round 7 on-screen check

An independent checker walked the 23 round 7 items on the practice copy (commit 640939471).
20 pass. Fix the four items below. Keep the change small; no refactors.

Rules (same as every round): do not commit, push or deploy. White-label rule: the word "Odoo"
must never appear in anything a user can see (labels, help, errors, translations). Technical
identifiers stay as they are. No personal paths in files. Bump the version of every module you
touch (patch level). Add or update a focused test for each fix. Vietnamese and Indonesian
translations for every new or changed string; remember a term inside an inline tag is extracted
with the tag (for example `<span>Text</span>`), so the msgid must match the extracted term.

## R8-1 Needs you panel: name printed twice on trip and clock-fix cards (B7-23 leftover)
HR user, Workforce, "Needs you" panel, all three languages. The card title is the person's name,
then the detail line repeats it: "Trip · Da Nang · 8 Feb 2027 – 10 Feb 2027 · Lan Nguyen" and
"Attendance fix · Tue 29 Dec · Lan Nguyen". Leave and overtime cards are already right. Drop the
repeated name on trip and attendance-fix cards (and any other kind built the same way).

## R8-2 Contract type "Employee" stays English (B7-17 leftover)
Add employee, step 3, contract type list, Vietnamese and Indonesian: 16 of 17 types are
translated, one still reads "Employee". Translate it (vi "Nhân viên", id "Karyawan") by the same
mechanism round 7 used for the other 16.

## R8-3 Half-day leave card says it twice
Needs you panel and leave queue: "Sick leave · 24 Mar 2027 · Half day, morning · Half a day"
(all languages). Show the half-day once: "Sick leave · 24 Mar 2027 · Half day, morning".

## R8-4 Add employee placeholder doubled in Vietnamese
Add employee: a placeholder reads "Ví dụ: Ví dụ: Nguyễn Văn Minh". Show "Ví dụ:" once. Check the
Indonesian string for the same doubling.

## Report
Append a "Round 8" section to docs/handovers/helpvideos/P7_BACKOFFICE_FIX_REPORT.md: per item,
what changed (files), the test, and what you could not verify. List the modules and new versions.
