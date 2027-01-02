# HELPVIDEOS batch 2 — fix round 1 (after the end-of-batch check)

Worker brief, stands alone. Worktree `hv-batch2`. Do not commit, push, deploy, run the app, the recorder or a
database. White-label: the word "Odoo" never appears in anything a user can see or hear. Keep product fixes
minimal, each with a test and a version bump; never change how pay or time is calculated; never widen access.
Another session works in `hv-batch3` on batch 3 files: do not add batch 3 work here.

## MUST FIX (video)
1. `office.match-a-clock-number` (en + vi, from about 55 s): right after Mai is chosen an amber banner
   "1 time-clock alert" / "1 thing needs attention — Sunrise has not called in since Mon 14 Dec" appears while
   the caption says "The list is clear". Before the click the card said "Nothing needs attention". Find out
   why matching a number raises the alert (practice clock that never called in becomes "expected" once a
   person is matched?). Fix the practice data (e.g. give the practice clock a recent call-in) or, if the
   screen is right, change the ending caption and proof so nothing false is said. In Vietnamese the Attention
   heading must not be cut off under the banner at the end.

## Product: a user would trip on these
2. Guided "Load pay data" (pb_import_wizard): when the server refuses the first step for lack of rights the
   user only sees a 2-second toast titled "Payobook Server Error" and the form sits unchanged. Show a plain,
   lasting message on the step in easy English (and vi/id), e.g. "You do not have permission to load pay
   data. Ask your payroll manager." Do not change who is allowed.
3. Workforce → Today at 390 px wide (pb_today): the header clips instead of wrapping ("All depa…", date shows
   only "Thu", middle menu items squeeze to one letter), the person's shift line is hidden, the job title is
   cut, and a strip of counters sits over the bottom of the page. Make it wrap and stay readable at 320–480 px
   without changing the desktop layout.
4. Matching misses (add terms + corpus lines, keep neighbours right): "how do I ask overtime for one of my
   staff", "how do I add overtime for Lan" → ask-overtime-for-someone; "làm thêm giờ cho nhân viên" → same;
   "khớp số máy chấm công" → match-a-clock-number; "check hours" → check-hours-and-download (not
   close-the-time).
5. Vietnamese wording on the attendance import: "Nhận phòng và Trả phòng" (hotel check-in/out) must be the
   clock-in/clock-out wording used elsewhere in the product; "huy hiệu" for a clock badge → the product's
   usual word for an employee's clock number/card. Workforce Patterns menu item has no Vietnamese label:
   add it (captions call it "Xoay ca"; use whatever the product already uses, and make captions agree).
6. Bank-file captions: English has one 90-character caption and Indonesian one of 105; split them as was done
   for Vietnamese (caption text only; no re-record needed if timings are unchanged — say so).

## Cosmetic within videos — fix only if cheap in the case script (no product change)
7. `office.see-who-is-late-today`: end after the list visibly shows everyone again (not on the Clear button
   with the list still filtered).
8. Captions sitting on the button being pressed: copy-last-weeks-shifts (~58 s, Done), ask-overtime (~51 s),
   upload-a-punch-file (~24 s, Choose file): place the caption clear of the target if the kit allows.

Everything else in the check is on the film-around list; add it to `B2_NEEDS.md` under "Cosmetic, listed"
(I will paste the list): do not fix.

End with: which cases to re-record, whether a re-seed is needed, tests run, versions bumped.
