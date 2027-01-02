# HELPVIDEOS batch 5 (Leave) — fix round after the independent end-of-batch check

Branch `hv-batch5`. You (the worker) edit files only: never commit, push, deploy, or touch a live
site. The orchestrator runs upgrades, tests and recordings and commits. You cannot reach the practice app.

Standing rules: the word "Odoo" must never appear in anything a user can see or hear (labels, captions,
voice text, emails, .po msgstr). Technical identifiers stay. All user-facing text in very easy English,
with Vietnamese (vi) and Indonesian (id) translations in the module's i18n files for every new or changed
string. Reuse existing Payobook components and styles. Bump each touched module's manifest version.

## Fix these (a user would trip on them)

1. **Employee never sees the reason on their own pages.** `pb_timeoff` approved-leave change
   (`models/leave_change.py`, alert kinds `leave_cancel` / `leave_trim` in `pb_me_portal`): the officer's
   "Reason for the employee" is only in the email. Show the reason in the employee alert (Alerts page)
   and on the leave's own line/detail in My Leave where the Cancelled / changed state shows. Plain text,
   escaped, no HTML injection.
2. **Half-day shortening alert repeats the old dates.** Cutting 1–2 Mar to end at midday gives
   "Your new dates are 1 Mar to 2 Mar". Say the half day (e.g. "1 Mar to 2 Mar (morning only on 2 Mar)")
   in alert, email and record line, all three languages.
3. **Escape does not close the new dialog** (`static/src/js/leave_change.js`, `leave_change.xml`,
   `dialog.pbto-modal.pbto-change`) when opened from Overview or the person drawer. Escape must close it
   (same as "Go back"), without closing the drawer behind it. Also make sure keyboard focus is visible on
   "Go back" and the date inputs, and focus returns to the button that opened the dialog.
4. **No "Show me how" on the public holidays screens.** `pb_help_videos/static/src/office.js`: the
   `office.add-public-holidays` guide is offered on Leave set-up only. Also offer it on the Holiday
   calendar tab of Time Off and the Holidays area (where the video itself works). Keep the access rule.
5. **Vietnamese (and Indonesian) gaps on the public holidays screen.** "Holiday details", "Save holiday",
   "Add standard holidays", "Leave guide" and any other untranslated string in
   `pb_timeoff/static/src/xml/pb_holidays.xml` / `pb_holidays.js`: add vi and id translations following
   the repo's PO loading rules (see how other JS/XML strings of this module are translated). Then update
   the narration/captions of `tools/help-video/cases/office.add-public-holidays.js` so the vi text names
   the Vietnamese button labels.
6. **Caption wording in `office.add-a-kind-of-leave.js`:** "Choose Save while you check the allowance"
   (and vi/id) is confusing; the case just presses Save and the kind stays switched off. Say that simply.
7. **"Fix this" for a blocked holiday** (`holiday_blockers.py`, `timeoff_fix.xml`): an approved leave the
   officer cannot change (their own, or still on an approval route) now shows no button and no
   explanation. Show one plain sentence saying why and who can change it.
8. **Leave officer without an attendance role gets no Leave videos.** Every Leave guide requires the
   Workforce menu entry. Check the real rule for opening Time Off (`pb_timeoff` access) and make the
   eleven Leave guides (and "Show me how" on those screens) available to anyone who can actually open
   and use that screen, without offering them to people who cannot. Do not weaken access to the screens.

## Do not change
- Finished-pay rule (whether leave in an already-paid month may be changed): owner decision pending.
- Indonesian voice reading English button names on back-office screens (accepted for back office).

## Report
Append to `docs/handovers/helpvideos/B5_LEAVE_VIDEOS_REPORT.md`: what changed per item, files, new
versions, tests added and run offline, which videos need re-recording, and anything not done with why.
