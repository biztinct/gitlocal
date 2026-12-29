# P6 review 5 — faults seen in the browser walk (round 5)

Audience: the builder of rounds 1 to 4. The standing rules in `P6_REVIEW3_PRODUCT_FIX_BRIEF.md` bind this round (no commit/push/database/service; the word "Odoo" never in a user-visible string; targeted guarded migrations only; no home-directory paths, passwords or customer data; easy English, natural Vietnamese and Indonesian; nothing customer-specific; bump versions when stored terms change; add offline tests). Do not touch `tools/help-video`.

Five walkers looked at the round-4 build in a real browser (English, Vietnamese, Indonesian; 390 px and 1280 px); a second checker reproduced each fault and located the cause. The items below are the ones chosen for this round: every fault introduced by this work, every should-fix fault on the employee pages, and the approval queue refresh in the back office. Fix every item. Where one cause covers several items (for example hours shown with a decimal point on Vietnamese and Indonesian employee pages), fix the cause once, for every page language, using the page language's own decimal mark. Append a `## Round 5` section to `docs/handovers/helpvideos/P6_REVIEW2_PRODUCT_FIX_REPORT.md` (per item: files, tests, what you could not test, and the final list of every module whose version changed since commit e01565cef).

## Items

### R5-1 (en_emp, should-fix)

**Where on screen:** practice copy :8181/my/work/timesheet?week=2027-02-08 (also /my/work/timesheet for the week of 28 Dec once both open days have a fix request) at 390 px

**Shown:** English. The 'Something wrong? Request a fix' form is shown with an EMPTY 'Day' list and a live 'Send to my manager' button. Pressing it opens 'Complete the required fields - Day', which the employee cannot do because there is no day to pick. Same at 1280.

**Expected:** When no day can be fixed (a future week, or every day already has a request), hide the form or show one plain line such as 'There is no day to fix in this week', with no send button.

**How to reproduce:** Sign in as lan, open My Timesheet, press 'Next week' six times (8-14 Feb 2027) and scroll to the form. Or send a fix for 28 Dec and 29 Dec, then look at the form for that week and press 'Send to my manager'.

**Cause (second checker):** `pb_ess_workforce/views/portal_templates.xml`:312 — Seen at 390 and 1280, English, on /my/work/timesheet?week=2027-02-08 and on /my/work/timesheet (week of 28 Dec, where 28 and 29 Dec already have a fix and the other days are in the future). The 'Something wrong? Request a fix' card shows a 'Day' list with zero options and a live 'Send to my manager' button. Pressing it does nothing but the browser's own bubble on the Day box ('Please select an item in the list.' in Chromium; I did not see the walker's exact wording), so the form can never be sent. Cause: the form is always drawn; the list only gets options for days with can_fix (ess_workforce.py lines 372-374: no fix yet and not a future day). That logic and the always-drawn form were already there at e01565cef; this work only added the id and the fix_day pre-select.

**Smallest fix proposed:** In portal_my_work_timesheet, set `<t t-set="fixable" t-value="any(d['can_fix'] for d in wk['days'])"/>` and wrap the `<form>` (lines 320-359) in `t-if="fixable"`; add `<p t-else="" class="pbme-muted">There is no day to fix in this week.</p>` (new sentence needs vi and id translations in pb_ess_workforce/i18n).

### R5-2 (en_emp, should-fix)

**Where on screen:** practice copy :8181/my/expenses/76 , practice copy :8181/my/trips/new , practice copy :8181/my/trips/55 at 390 px

**Shown:** English. The employee's own claim and trip pages say 'Their manager': heading 'With Minh Tran (Their manager)', step name 'Their manager', pop-up 'Sent to Minh Tran (Their manager).', and 'Waiting for Minh Tran (Their manager). You can take it back until it is authorised.' Same at 1280.

**Expected:** On the employee's own pages it should read 'Your manager'.

**How to reproduce:** As lan: Expenses > New claim > add a receipt, amount, Meals > Send for approval. Or Business trips > New trip (see 'Who approves it'), send it and open the trip.

**Cause (second checker):** `pb_me_expense/models/me_expense.py`:499 — Seen at 390 and 1280, English. I sent claim /my/expenses/76: pop-up 'Sent to Minh Tran (Their manager).', heading 'With Minh Tran (Their manager)', step 'Their manager' (then took it back so it is a draft again). /my/trips/55 shows step 'Their manager' and 'Waiting for Minh Tran (Their manager). You can take it back until it is authorised.'; /my/trips/new shows 'Their manager' under who approves. Cause: the employee pages print the approval route's stored step title, which is written for approvers ('Their manager', expense_claim.py line 79; trip ladder words me_trip.py line 88). Expense: me_expense.py lines 499 and 545 use step.title raw. Trip: every step name goes through _engine_word (me_trip.py line 200; used at 668, 694, 728). Same at e01565cef.

**Smallest fix proposed:** Display-only swap on the employee's own pages, keeping the stored route title untouched for approvers. Trip: at the top of `_engine_word` (pb_me_trip/models/me_trip.py line 200) add `if text == 'Their manager': return self.env._('Your manager')`. Expense: add the same small helper in pb_me_expense/models/me_expense.py and use it for `active.title` (line 499) and `step.title` (line 545). Add 'Your manager' to the vi and id files of both modules. A step the employer renamed keeps the employer's name.

### R5-3 (en_emp, should-fix)

**Where on screen:** practice copy :8181/my/requests?filter=done at 390 px

**Shown:** English. The 'Done' filter (count '5 done') lists two items that are not done: 'Expense claim - 250,000 d - 1 receipt' with status 'Draft' (a claim taken back, not sent) and 'Timesheet fix - 21 Dec 2026' with status 'Draft' (saved with the message 'Saved. Your manager will add the times and review it.'). The Expenses page counts the same draft claim as '1 need you' / 'Waiting on you 1'. Same at 1280.

**Expected:** A draft is not finished. It should be under 'Waiting on you' (or its own group), and the counts on My requests and Expenses should agree.

**How to reproduce:** As lan: send an expense claim, open it, press 'Take back'. On My Timesheet (week of 21 Dec) send a fix with a reason but no times. Open Requests > Done.

**Cause (second checker):** `pb_me_portal/models/pb_me_home.py`:943 — Seen at 390 and 1280, English, /my/requests?filter=done: header '0 waiting on you, 11 with someone, 5 done' and the Done list holds 'Expense claim · 250,000 ₫ · 1 receipt — Draft' and 'Timesheet fix · 21 Dec 2026 — Draft'. /my/expenses counts the same claim as '1 need you' / 'Waiting on you 1'. Cause: every 'draft' status is given the tone 'off', and REQUEST_BUCKETS (pb_me_home.py lines 79-80) files 'off' under Done. The Expenses page uses its own table where draft = 'act' (me_expense.py line 41), so the two pages disagree. A timesheet fix saved without times stays a draft that the manager or HR completes (ess_workforce.py request_fix), so it is waiting on someone else, not finished. Same mappings at e01565cef.

**Smallest fix proposed:** Expense claim source, pb_me_expense/models/pb_me_home.py line 57: `'draft': (_('Draft'), 'act')` so it matches the Expenses page. Timesheet fix source, pb_me_portal/models/pb_me_home.py line 943: `'draft': (_('Draft'), 'wait')`. Leave REQUEST_BUCKETS alone (cancelled and withdrawn items rightly stay under Done). Update the two bucket tests that expect draft under done.

### R5-4 (en_emp, minor, introduced by this work)

**Where on screen:** practice copy :8181/my/work/timesheet (status) and practice copy :8181/my/requests at 390 px

**Shown:** English. The same timesheet fix is called 'Submitted' on the timesheet and 'With your manager' on My requests, while leave, overtime, expenses and trips all say 'Waiting for approval'.

**Expected:** One wording for the same status on both pages (the brief asked for the same words as the Requests page).

**How to reproduce:** As lan send a timesheet fix with times, then open Requests.

**Cause (second checker):** `pb_ess_workforce/models/ess_workforce.py`:382 — Seen at 390 and 1280, English. The fixes for 26, 28 and 29 Dec read 'Submitted' on /my/work/timesheet and 'With your manager' on /my/requests; leave, overtime, expenses and trips read 'Waiting for approval' on both. Cause: this work added line 382 `states['submitted'] = _('Submitted')` on the timesheet (not in e01565cef, where the record's own status label was used), while My requests keeps 'With your manager' (pb_me_portal/models/pb_me_home.py line 944, unchanged). The mismatch between the two pages was there before in another form, but the word now on the timesheet was chosen by this work and it does not match.

**Smallest fix proposed:** ess_workforce.py line 382: `states['submitted'] = _('Waiting for approval')` (already translated in this module), and pb_me_portal/models/pb_me_home.py line 944: `'submitted': (_('Waiting for approval'), 'wait')` (already translated there too). Both pages then use the same words as leave, overtime, expenses and trips.

### R5-5 (en_emp, minor, introduced by this work)

**Where on screen:** practice copy :8181/my/taxsheet at 390 px

**Shown:** English. The 'Period' column now stays in place when the table is swiped, but letters and digits from the columns sliding underneath show in the narrow strip to the left of it (for example 'GF' in the heading row and ',0' in each row, at the card's left edge).

**Expected:** Nothing visible to the left of the fixed first column.

**How to reproduce:** As lan open More > Tax Sheet at phone width and swipe the table a little to the left.

**Cause (second checker):** `pb_me_portal/static/src/scss/me_portal.scss`:179 — Seen at 390, English, /my/taxsheet, zoomed 3x after swiping the table 110 px and 185 px: to the left of the fixed 'Period' column a 12 px strip shows pieces of the columns sliding under it (',9,' in each row at 110 px; an 'S' in the heading row and '₫' in each row at 185 px). Cause: the card has 12 px padding (line 177) and the first column sticks at `left: 0`, which is the inside edge of that padding (measured: card edge 15, cell 28), so the padding strip stays uncovered. The sticky first column (lines 179-182) was added by this work.

**Smallest fix proposed:** In the rule at lines 179-182 change `left: 0` to `left: -12px` and add `padding-left: 22px`, so the fixed cell covers the strip. Tried by injection at scroll 0, 110 and 185: nothing shows left of Period. (A box-shadow on the cell did not cover it.) Side effect: the Period text sits 12 px further right when the table is not scrolled.

### R5-6 (vi_emp, should-fix)

**Where on screen:** practice copy :8182/vi/my/expenses/76 (same on /vi/my/expenses/77) at 390 px

**Shown:** Vietnamese expense claim page shows English approver step names, at 390 and 1280: banner "Đang ở chỗ Minh Tran (Their manager)", toast "Đã gửi tới Minh Tran (Their manager).", progress steps "Their manager" and "Finance approver".

**Expected:** Vietnamese step names, as the trip page already shows for the same route ("Người duyệt tài chính"), e.g. "Quản lý của bạn" / "Người duyệt tài chính".

**How to reproduce:** As lan open /vi/my/expenses/new, add a receipt picture, amount 150000, pick "Chi phí đi lại", press "Gửi duyệt"; read the banner, toast and step line on the claim page.

**Cause (second checker):** `pb_me_expense/models/me_expense.py`:499 — Reproduced at 390 and 1280 on /vi/my/expenses/77 and /76: banner "Đang ở chỗ Minh Tran (Their manager)", step line "Their manager" / "Finance approver", and with ?done=sent the message "Đã gửi tới Minh Tran (Their manager).". The trip page for the same route shows Vietnamese step names. Cause: status() (line 499) and steps() (line 545) hand the stored route step title (plain Char saved in English when the route was laid) straight to the template (pb_me_expense/views/portal_templates.xml 405-406, 468-469). The trip page passes the same title through _engine_word() (pb_me_trip/models/me_trip.py:200). Both lines are identical at e01565cef, so this was already there.

**Smallest fix proposed:** In me_expense.py add the same lookup the trip page uses (import code_translations from odoo.tools.translate; helper that returns code_translations.get_python_translations(module, lang).get(title) for module in ('pb_me_expense', 'biz_approval_workflow'), else the stored title) and wrap active.title at line 499 and step.title at line 545. pb_me_expense/i18n/vi_VN.po already carries both words as odoo-python terms (line 885 'Their manager' -> 'Quản lý trực tiếp', line 484 'Finance approver'), id_ID.po too, so no new translation lines are needed. Custom step names typed by an admin fall through unchanged.

### R5-7 (vi_emp, should-fix)

**Where on screen:** practice copy :8182/vi/my/work/timesheet at 390 px

**Shown:** Vietnamese timesheet uses a decimal point everywhere, at 390 and 1280: tiles "32.0 giờ", "0.0 giờ", "-32.0 giờ"; rows "8.0", "-8.0", "0.0". The "Đã làm" column also mixes "0" and "0.0" in the same week (29 Dec shows 0.0 after a 0-minute clock in/out, other days show 0).

**Expected:** Page-language numbers: "32 giờ" / "8" / "−8" (or "32,0" with a decimal comma), one zero style per column. Home already shows "32 giờ theo lịch".

**How to reproduce:** As lan open /vi/my/work/timesheet (also ?week=2026-12-21).

**Cause (second checker):** `pb_ess_workforce/views/portal_templates.xml`:281 — Reproduced at 390 and 1280 on /vi/my/work/timesheet: tiles "32.0 giờ", "0.0 giờ", "-32.0 giờ"; rows "8.0", "-8.0"; the worked column shows "0" on most days and "0.0" on 29 Dec. Cause: the template prints the raw Python numbers with t-esc (tiles lines 281-283: wk['totals']['sched'/'entered'/'delta']; rows lines 297-299: d['sched'], d['entered'], d['delta']), so a float prints with a point and an int prints bare. The brief's number item (P10) only covered the leave pages; these lines are unchanged from e01565cef (the work only reshaped the table for phones).

**Smallest fix proposed:** Wrap the six values in the page-language number helper already used further down the same file (lines 861/869): t-out="env['pb.me.home'].fmt_num(wk['totals']['sched'])" etc. for the three tiles and the three row cells. Keep the d['delta'] < 0 test on the raw number. Gives "32 giờ", "8", "-8", one zero style, decimal comma when needed.

### R5-8 (vi_emp, should-fix)

**Where on screen:** practice copy :8182/vi/my/work/schedule at 1280 px

**Shown:** Vietnamese shifts page shows "32.0 giờ theo lịch", "40.0 giờ theo lịch" and "8.0 giờ" on every shift card (390 and 1280). An empty week on the same page shows "0 giờ theo lịch".

**Expected:** "32 giờ theo lịch", "8 giờ" (or decimal comma), same as Home ("32 giờ theo lịch").

**How to reproduce:** As lan open /vi/my/work/schedule.

**Cause (second checker):** `pb_ess_workforce/models/ess_workforce.py`:248 — Reproduced at 390 and 1280 on /vi/my/work/schedule: "32.0 giờ theo lịch", "40.0 giờ theo lịch", every shift card "8.0 giờ"; an empty week shows "0 giờ theo lịch". Cause: the label is built with the raw float: line 248 _('%(hours)s h scheduled', hours=hours) and lines 287-288 _('%(hours)s h', hours=round(shift.planned_hours or 0.0, 2)). The empty week prints "0" only because sum() of nothing is an int. Same code at e01565cef (lines 240 and 279).

**Smallest fix proposed:** Format the number before it goes into the sentence, with the helper this work added in the same class: hours=self._leave_number(hours) at line 248 and hours=self._leave_number(shift.planned_hours or 0.0) at lines 287-288 (keeps 7,75-style shifts, drops trailing .0, uses the page decimal mark). Leave the numeric 'hours' key as it is. pb_me_portal/tests/test_me_home_cards.py already expects "38 h scheduled".

### R5-9 (vi_emp, should-fix)

**Where on screen:** practice copy :8182/vi/my/work/overtime at 1280 px

**Shown:** Vietnamese overtime list uses a decimal point (390 and 1280): tile "SỐ GIỜ ĐÃ DUYỆT 0.0 giờ"; columns Dự kiến / Thực tế / Đã duyệt show "2.5", "2.0", "0.0".

**Expected:** "2,5", "2", "0" and "0 giờ" (decimal comma, no trailing .0), as the leave pages now do.

**How to reproduce:** As lan send an overtime request of 2.5 hours on /vi/my/work/overtime, then read the tiles and the table.

**Cause (second checker):** `pb_ess_workforce/views/portal_templates.xml`:701 — Reproduced at 390 and 1280 on /vi/my/work/overtime (8 requests present): tile "SỐ GIỜ ĐÃ DUYỆT 0.0 giờ"; columns show "2.5", "2.0", "0.0". Cause: raw floats printed with t-esc: line 701 ot['total_approved'], lines 714-716 r['planned'], r['actual'], r['approved'] (values are round(x, 2) floats from get_my_overtime, ess_workforce.py 1361-1371). Unchanged from e01565cef; the work only translated the type names and the badge.

**Smallest fix proposed:** In the template wrap the four values: t-out="env['pb.ess.workforce']._leave_number(ot['total_approved'])" and the same for r['planned'], r['actual'], r['approved'] (keeps quarter hours, gives "2,5", "2", "0"). env['pb.me.home'].fmt_num(...) also works if one decimal is enough.

### R5-10 (vi_emp, should-fix)

**Where on screen:** practice copy :8182/vi/my/work/overtime at 390 px

**Shown:** At 390 the overtime table squeezes the first columns: each date breaks over 4 lines ("26 / thg / 12 / 2026") and each type name over 5-6 lines ("Việt / Nam / — Làm / thêm / cuối / tuần"). The status column is off screen until the table is swiped (hint "Vuốt ngang để xem tất cả các cột." is shown). After swiping, the status "Đang chờ duyệt" is on one line.

**Expected:** Date on one line in short form (as the timesheet now does at 390), type name on one or two lines.

**How to reproduce:** As lan, with at least one overtime request, open /vi/my/work/overtime at 390x844 and look at the table.

**Cause (second checker):** `pb_ess_workforce/static/src/scss/ess_workforce.scss`:114 — Reproduced at 390 on /vi/my/work/overtime: date cell is 55 px wide and breaks over 4 lines ("27 / thg / 12 / 2026", cell 143 px tall), type cell is 65 px and breaks over 5 lines; table is 523 px in a 358 px box so the status column is off screen until swiped. No page-level overflow. Cause: the seven-column .pbew-wk table has no width rules for its text columns, so when it overflows the browser squeezes the two wrappable columns to their narrowest. This work gave only the timesheet table a phone layout (.pbew-timesheet, lines 129-140); the overtime table markup (template lines 704-722) and these styles are unchanged from e01565cef.

**Smallest fix proposed:** In ess_workforce.scss next to the .pbew-wk block add: .pbew-wk:not(.pbew-timesheet) td:first-child { white-space: nowrap; } and .pbew-wk:not(.pbew-timesheet) td:nth-child(2) { min-width: 10em; }. Tried in the browser by injecting the rule: date on one line, type on two lines, no page overflow (table grows to 656 px and still swipes; the hint stays). A short date at phone width like the timesheet (d-sm-none / 'd MMM') would be a further step.

### R5-11 (vi_emp, should-fix)

**Where on screen:** practice copy :8182/vi/my/work/schedule?week=2031-06-02 at 390 px

**Shown:** On a week far away (2-8 Jun 2031) the two blocks are still headed "Tuần này" and "Tuần sau", with no date range anywhere in the heading; the chips read "Đã xác nhận 0 trên 0" (390 and 1280).

**Expected:** The week's own dates as the heading (e.g. "2 thg 6 – 8 thg 6 2031"); "Tuần này" only for the current week; no "0 trên 0" chip for a week without shifts.

**How to reproduce:** As lan open /vi/my/work/schedule?week=2031-06-02 (or press "Sau đó" a few times).

**Cause (second checker):** `pb_ess_workforce/models/ess_workforce.py`:237 — Reproduced at 390 and 1280. /vi/my/work/schedule?week=2031-06-02 heads the two blocks "Tuần này" and "Tuần sau" with chips "Đã xác nhận 0 trên 0". It also happens after one press of "Sau đó": ?week=2027-01-04 shows the week of 4 Jan under "Tuần này" and 11 Jan under "Tuần sau". Cause: line 237 labels by position in the list ('This week' if w == 0 else 'Next week'), not by date; the chip at template line 204 is an unconditional t-else. Same at e01565cef (line 229).

**Smallest fix proposed:** Line 237: compare with today's Monday: this_monday = self._monday(); label = _('This week') if wstart == this_monday else _('Next week') if wstart == this_monday + timedelta(days=7) else '%s – %s' % (fmt(wstart), fmt(wstart + timedelta(days=6))) with fmt = self.env['pb.me.home'].fmt_date. In pb_ess_workforce/views/portal_templates.xml line 204 change t-else="" to t-elif="w['total']" so a week with no shifts shows no count chip.

### R5-12 (id_emp, should-fix)

**Where on screen:** practice copy :8183/id/web/login at 390 px

**Shown:** Indonesian sign-in, after a wrong password: red box reads "Kata sandi/log masuk salah". "log masuk" is Malay, the same word P2 removed from the button. (Button still reads "Masuk" and both placeholders stay Indonesian.)

**Expected:** Natural Indonesian, e.g. "Email atau kata sandi salah".

**How to reproduce:** Open /id/web/login, type lan@sunrise.example with a wrong password, press Masuk.

**Cause (second checker):** `pb_me_portal_website/views/pbme_chrome.xml`:19 — Seen at 390 and 1280: after a wrong password on /id/web/login the red box reads "Kata sandi/log masuk salah" (button still "Masuk"). The text is the base sign-in error term (web/i18n/id.po, msgid "Wrong login/password", set in web/controllers/home.py:137). The uncommitted P2 work only overrode the button and the two placeholders in pbme_login_words; the error line was never covered. Already there before this work.

**Smallest fix proposed:** Override the wording in pb_me_portal_website, not in the base system: add a small web_login override (controllers/) that, when the page language is vi/id and qcontext['error'] equals the base translation of "Wrong login/password", replaces it with the module's own code term, e.g. _("Wrong email or password") with id_ID msgstr "Email atau kata sandi salah" (and a vi_VN msgstr). Code term, so no migration row; bump the module version and extend test_phone_app.py.

### R5-13 (id_emp, should-fix)

**Where on screen:** practice copy :8183/id/my/work/timesheet at 390 px

**Shown:** Indonesian pages show hours with a decimal point. Timesheet: tiles "32.0 jam", "0.0 jam", "-32.0 jam"; rows "8.0", "-8.0", "0.0" (and the Bekerja column mixes "0" with "0.0"). Shifts (/id/my/work/schedule): "32.0 jam dijadwalkan", "40.0 jam dijadwalkan", "8.0 jam". Overtime (/id/my/work/overtime): "0.0 jam", "3.5", "2.0", "0.0". Same at 1280.

**Expected:** Decimal comma and no trailing zero, as My Leave now does: "32 jam", "8 jam", "3,5".

**How to reproduce:** As lan open /id/my/work/timesheet, /id/my/work/schedule and /id/my/work/overtime (after sending a 3.5 hour request).

**Cause (second checker):** `pb_ess_workforce/models/ess_workforce.py`:248 — Seen at 390 and 1280 in Indonesian: timesheet tiles "32.0 jam / 0.0 jam / -32.0 jam", rows "8.0", "-8.0", "0.0" beside a bare "0"; schedule "32.0 jam dijadwalkan", "40.0 jam dijadwalkan", "8.0 jam"; overtime "0.0 jam", "3.5", "2.0", "0.0". These pages print rounded Python floats raw. The uncommitted P10 work added _leave_number() but used it only for leave balances. Already there before this work (P10 scope was the leave pages).

**Smallest fix proposed:** Run every displayed hour figure through the existing self._leave_number(): hours at lines 222/248 (week total), 287-288 (shift hours_label), 1361-1363 and 1371 (overtime planned/actual/approved/total). For the timesheet, add label keys in get_my_week (after line 370) for each day's sched/entered/delta and for totals, and print those in pb_ess_workforce/views/portal_templates.xml lines 280-282 and 294-296, keeping the numeric d['delta'] for the '< 0' test. Add a vi/id test next to the existing leave number test.

### R5-14 (id_emp, should-fix)

**Where on screen:** practice copy :8183/id/my/pay at 390 px

**Shown:** After "Tampilkan jumlah" the salary reads "18,000,000 ₫" (comma groups). At 1280 the same figure shows without pressing anything. Payslip pages on the same site show "18.000.000 ₫".

**Expected:** "18.000.000 ₫" (dot groups) on Indonesian pages.

**How to reproduce:** As lan open /id/my/pay (Home > "Jelaskan gaji saya"), tap "Tampilkan jumlah".

**Cause (second checker):** `pb_pay/models/pb_pay_bands.py`:157 — Seen: /id/my/pay shows "18,000,000 ₫" at 1280 straight away and at 390 after pressing "Tampilkan jumlah", while the payslip and tax pages show dot groups ("18.000.000 ₫"). Cause: pb.pay.bands._money formats with a fixed '{:,.{d}f}' (always comma groups, point decimal) and the portal controller uses it for pay_label, band and last-change amounts. pb_pay is not touched by the uncommitted work.

**Smallest fix proposed:** In _money replace the fixed format with the reader's language format, e.g. text = formatLang(self.env, float(amount or 0.0), digits=decimals) (odoo.tools.misc.formatLang, grouping on), keeping the existing symbol placement. That corrects /my/pay (controllers/portal.py lines 128-149) and every other caller in one place; update any pb_pay test that asserts comma groups.

### R5-15 (id_emp, should-fix)

**Where on screen:** practice copy :8183/id/my/pay at 390 px

**Shown:** Note at the bottom: "…hubungi manajer atau tim SDM untuk memeriksanya bersama." Uses "manajer" and "SDM" while every other employee page says "atasan" and "HR". Same at 1280.

**Expected:** "…hubungi atasan atau HR untuk memeriksanya bersama."

**How to reproduce:** As lan open /id/my/pay and read the last card.

**Cause (second checker):** `pb_pay/i18n/id_ID.po`:1799 — Seen at both widths on /id/my/pay: "…hubungi manajer atau tim SDM untuk memeriksanya bersama." The employee modules checked (pb_me_portal, pb_ess_workforce, pb_ask_hr) no longer contain "SDM" at all and use "atasan"/"HR" (briefs P5, P11, round 2 item 7, R3-14, R4-8). pb_pay/i18n/id_ID.po was not part of the uncommitted work, so these two lines were left behind.

**Smallest fix proposed:** Line 1799 msgstr -> "Halaman ini hanya memuat data Anda sendiri. Jika ada angka yang tampak keliru, hubungi atasan atau HR untuk memeriksanya bersama." (stored view term of pb_pay.portal_my_pay: needs one targeted update_field_translations migration row plus a version bump). Line 5012 (code term in controllers/portal.py) -> "…Hubungi atasan atau HR jika ada pertanyaan." (no migration needed).

### R5-16 (id_emp, should-fix)

**Where on screen:** practice copy :8183/id/my/trips/55 at 390 px

**Shown:** Trip detail on a phone: the place name breaks inside words over four lines ("Đà / Nẵng, / Vietna / m") and the trip number "BT/2026/0055" is covered by the "Menunggu persetujuan" badge (reads "BT/2026/005"). Fine at 1280.

**Expected:** Place name on one or two whole-word lines; trip number fully visible; badge not on top of text.

**How to reproduce:** As lan send a trip to "Đà Nẵng" from /id/my/trips/new, then view the trip at 390 wide.

**Cause (second checker):** `pb_me_trip/static/src/scss/me_trip.scss`:424 — Seen at 390 on /id/my/trips/55: the place name is squeezed into a 73 px box and breaks as "Đà / Nẵng, / Vietna / m"; "BT/2026/0055" runs under the "Menunggu persetujuan" pill. Fine at 1280. Cause: .pbtr-card-head is one flex row (icon + title + a no-wrap pill about 173 px wide) and .pbtr-card-where has overflow-wrap: anywhere. The stylesheet is unchanged by the uncommitted work (only the English status label changed), so it was already there.

**Smallest fix proposed:** Inside the existing @media (max-width: 560px) block add: .pbtr-card-head { display: grid; grid-template-columns: auto minmax(0, 1fr); } .pbtr-card-head > .pbtr-pill { grid-column: 2; justify-self: start; } and change line 88 to overflow-wrap: break-word. Tried live in the browser: place name on one line, trip number fully visible, pill on its own line under the dates, no sideways overflow; the new-trip card (no pill) is unaffected.

### R5-17 (id_emp, should-fix)

**Where on screen:** practice copy :8183/id/my/trips/new at 390 px

**Shown:** Under the dates the day count reads "3 beberapa hari lagi, menghitung kedua ujungnya" (number followed by "beberapa hari lagi"). Same kind of fault as P5's "2 beberapa hari yang lalu". Same at 1280.

**Expected:** e.g. "3 hari, termasuk hari pertama dan terakhir".

**How to reproduce:** As lan open /id/my/trips/new and pick first day 18/01/2027, last day 20/01/2027.

**Cause (second checker):** `pb_me_trip/i18n/id_ID.po`:1056 — Seen at 390 on /id/my/trips/new with 18/01/2027 to 20/01/2027: "3 beberapa hari lagi, menghitung kedua ujungnya". The plural term "days away, counting both ends" is translated as "beberapa hari lagi…" (a few more days) and is printed after the number; the singular (line 1043) says "hari lagi…", also wrong sense. Lines not touched by the uncommitted work.

**Smallest fix proposed:** Line 1056 msgstr -> "hari, termasuk hari pertama dan terakhir"; line 1043 (singular) the same. Both are stored view terms of pb_me_trip.portal_trip_form, so add a targeted migration (pb_me_trip has no migrations folder yet) that rewrites these two id_ID terms only when the stored value is the old text, and bump the version.

### R5-18 (id_emp, should-fix)

**Where on screen:** practice copy :8183/id/my/expenses/76 at 390 px

**Shown:** Expense claim detail has English step names: banner "Dikirim ke Minh Tran (Their manager).", card "Ada di Minh Tran (Their manager)", progress steps "Their manager" and "Finance approver". Same at 1280.

**Expected:** Indonesian, matching the trip page: "Atasan langsung", "Pemberi persetujuan keuangan".

**How to reproduce:** As lan create a claim at /id/my/expenses/new (receipt, 250000, Makanan), send it, read the detail page.

**Cause (second checker):** `pb_me_expense/models/me_expense.py`:499 — Seen at both widths on /id/my/expenses/76: "Ada di Minh Tran (Their manager)" and steps "Their manager", "Finance approver". The approval route stores its step titles once, in English (expense_claim.py:79), and the employee expense page prints the stored title raw, while the trip page passes the same stored words through _engine_word (pb_me_trip/models/me_trip.py:200) and shows "Atasan langsung" / "Pemberi persetujuan keuangan". Only the status label changed in these files in the uncommitted work.

**Smallest fix proposed:** Translate the two shipped default titles at display time in me_expense.py lines 499 and 545: e.g. words = {'Their manager': _('Their manager'), 'Finance approver': _('Finance approver')}; title = words.get(step.title, step.title or '') (renamed steps stay as the employer wrote them). The msgids already exist in pb_me_expense/i18n/id_ID.po (lines 1106 and 1073); change their msgstr to "Atasan langsung" and "Pemberi persetujuan keuangan" to match the trip page. Code terms, no migration.

### R5-19 (id_emp, should-fix)

**Where on screen:** practice copy :8183/id/my/work/overtime at 390 px

**Shown:** Overtime list on a phone: the Jenis column is 72 px wide, so "Vietnam — Lembur akhir pekan" wraps one word per line over five lines and the date wraps to two ("2 Jan / 2027"); each row is 122 px tall. (Status badge itself stays on one line.)

**Expected:** Type name on one or two lines; date on one line.

**How to reproduce:** As lan send a weekend overtime request, then view /id/my/work/overtime at 390 wide.

**Cause (second checker):** `pb_ess_workforce/static/src/scss/ess_workforce.scss`:121 — Seen at 390 on /id/my/work/overtime: Jenis column 72 px, "Vietnam / — / Lembur / akhir / pekan" on five lines, date on two lines, rows 122 px tall. The table already scrolls sideways (639 px wide in a 360 px card), so every column sits at its narrowest. The layout was the same before this work (the type name was English then, also one word per line); the uncommitted change only stopped the status badge from wrapping.

**Smallest fix proposed:** After the .pbew-wk block add: .pbew-wk:not(.pbew-timesheet) td:first-child { white-space: nowrap; } and @media (max-width: 767.98px) { .pbew-wk:not(.pbew-timesheet) td:nth-child(2) { min-width: 11em; } }. Tried live: date on one line, type on two lines, rows 61 px; the table still scrolls sideways as its hint says.

### R5-20 (id_emp, should-fix, introduced by this work)

**Where on screen:** practice copy :8183/id/my/alerts at 390 px

**Shown:** Top bar title breaks inside the word: "Pemberitahua" on line one, "n" on line two (title box 99 px wide, overflow-wrap: anywhere).

**Expected:** The single word "Pemberitahuan" on one line (scaled down if needed), per P7.

**How to reproduce:** As lan open /id/my/alerts at 390 wide.

**Cause (second checker):** `pb_me_portal_website/static/src/scss/pbme_appbar.scss`:23 — Seen at 390 on /id/my/alerts: top bar title reads "Pemberitahua" / "n". The title box is 98.6 px, the font is 14.04 px, and the rule now has overflow-wrap: anywhere. Before the uncommitted P7 change the title was one line cut with "…"; the change swapped the cut for a break inside the word, so this exact fault is new.

**Smallest fix proposed:** Give the title more room and stop breaking inside short words: title font clamp(12px, 3.4vw, 16px)/1.2 with overflow-wrap: break-word (line 23-24); language switch max-width 26vw -> 21vw (line 33); and a 2px gap for .navbar-nav in the top bar (it uses Bootstrap gap-2). Tried live at 390: title box 130 px, "Pemberitahuan" on one line, bell/language/account still end at 375 px, no sideways overflow. Update tests/appbar.test.cjs to match.

### R5-21 (id_emp, should-fix)

**Where on screen:** practice copy :8183/id/my/work/leave at 1280 px

**Shown:** "Ajukan cuti" card at desktop width: the "Hari terakhir" date box runs past the card (box right edge 1197 px, card edge 1195 px, other fields end at 1174 px). The "Waktu cuti" list is 121 px wide and cuts its value to "Sehari penu".

**Expected:** Both date boxes inside the card, in line with the other fields; "Sehari penuh" fully readable.

**How to reproduce:** As lan open /id/my/work/leave at 1280x800 and look at the right-hand form.

**Cause (second checker):** `pb_ess_workforce/static/src/scss/ess_workforce.scss`:206 — Seen at 1280 on /id/my/work/leave: in the 320 px "Ajukan cuti" card the two date boxes are 145.5 px each plus a 10 px gap (301 px) in a 278 px space, so "Hari terakhir" ends at 1197 px, past the card edge (1195) and other fields (1174). "Waktu cuti" is 121 px and shows "Sehari penu". Cause: .pbew-lvform-dates uses 1fr 1fr, which cannot shrink below the date box's own minimum. Line unchanged by the uncommitted work.

**Smallest fix proposed:** Change to grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)). Tried live: at 1280 the two dates stack full width inside the card (896 to 1174) and the "Waktu cuti" list is 252 px ("Sehari penuh" readable); at 390 the dates stay side by side (154 px each) with no overflow.

### R5-22 (id_emp, minor, introduced by this work)

**Where on screen:** practice copy :8183/id/my/ask-hr/new at 390 px

**Shown:** Long top bar titles wrap to three lines that fill the bar edge to edge (title box 0 to 52.6 px in a 54 px bar): "Tanya HR: / pertanyaan / baru", "Kesalahan / pekerjaan / saya", "Rincian / perjalanan / dinas". Readable, not cut, bell and language controls stay on screen.

**Expected:** Two lines at most with some space above and below (P7).

**How to reproduce:** As lan open /id/my/ask-hr/new at 390 wide.

**Cause (second checker):** `pb_me_portal_website/static/src/scss/pbme_appbar.scss`:23 — Seen at 390: "Tanya HR: / pertanyaan / baru", "Rincian / perjalanan / dinas", "Kesalahan / pekerjaan / saya" fill the top bar on three lines (title box 0 to 52.6 px in a 53.6 px bar). Readable, nothing pushed off screen. Before the uncommitted P7 change these were one line cut with "…"; the three-line wrap is the new behaviour and misses P7's "two lines".

**Smallest fix proposed:** Same change as fault 8 (title clamp(12px, 3.4vw, 16px)/1.2 with overflow-wrap: break-word; language switch max-width 21vw; 2px gap in the top bar's .navbar-nav). Tried live at 390 on id and vi: these titles take two lines (31.8 px high in a 53 px bar) and the controls stay on screen.

### R5-23 (id_emp, minor, introduced by this work)

**Where on screen:** practice copy :8183/id/my/taxsheet at 390 px

**Shown:** With the tax table scrolled to the right, the first column stays in place (good) but it starts 13 px inside the box, so scrolled header text shows in the gap at the left edge ("EH" from "…KESEHATAN" beside "PERIODE").

**Expected:** Nothing visible to the left of the fixed first column.

**How to reproduce:** As lan open /id/my/taxsheet at 390 wide and swipe the table fully left.

**Cause (second checker):** `pb_me_portal/static/src/scss/me_portal.scss`:180 — Seen at 390 on /id/my/taxsheet with the table scrolled fully: the fixed first column starts 13 px inside the card (1 px border + 12 px padding of .pbme-tablewrap), and scrolled header text shows in that strip ("EH" beside "PERIODE"). The fixed first column was added by the uncommitted S4 change with left: 0, which sticks at the inner edge of the padding, not at the card edge.

**Smallest fix proposed:** Change left: 0 to left: -12px in the .pbme-taxtable :is(th, td):first-child rule (the wrapper's own padding). Tried live: nothing shows to the left of "PERIODE" when scrolled, and nothing moves at rest. (A box-shadow patch was also tried and does not work on these cells.)

### R5-24 (en_off, should-fix)

**Where on screen:** practice copy :8184/bizapp/pb_workforce (Workforce > Time Off > Overview) at 1280 px

**Shown:** English, signed in as hoa. When a sick-leave request is approved or refused from the right-hand Needs you panel itself (tick or cross on its card), the panel count drops (4 to 3, then 3 to 2) but the Approval queue in the middle does not change: the request just refused (10 Mar 2027) is still listed as 'Waiting for approval' with live Approve and Refuse buttons, and the count chip still reads '6 Waiting for approval'. Still wrong 11 seconds later; a fresh page load shows 5. Only the panel's own two requests were sent (pb.approval.inbox/act and get_team_data); nothing re-read the list.

**Expected:** The Approval queue, its tab counts and the 'Waiting for approval' chip should refresh straight away when a request is decided from the Needs you panel, the same way the panel now refreshes when the decision is made in the list (item P1, the other direction).

**How to reproduce:** As hoa open Workforce > Time Off with at least two sick-leave requests waiting. In the Needs you panel press the cross on the first card, type a reason, press Refuse. Scroll the Approval queue: the refused request is still there with Approve/Refuse.

**Cause (second checker):** `pb_mission/static/src/js/pb_dock.js`:551 — Reproduced at 1280, English, hoa, Workforce > Time Off. Before: chip '5 Waiting for approval', sick leave 17 Mar and 24 Mar listed, panel count 2. Refused the first card from the Needs you panel (reason typed, Refuse). After 3 s and after 12 s: panel count 1, but the list still showed 17 Mar 'Waiting for approval' with Approve/Refuse and the chip still read 5. Only pb.approval.inbox/act and get_team_data were called. After a reload: chip 4, 17 Mar gone. Cause: WfDock._afterAct (and approveAllClean) only reloads the dock itself; it never triggers the shared 'pb:approvals-changed' event, and PbTimeoff has no listener for it. The uncommitted work only wired the other direction (list -> panel), so this direction was never there (not a regression).

**Smallest fix proposed:** pb_dock.js: in _afterAct, replace the final `this.load(true);` with `this.env.bus.trigger("pb:approvals-changed", { from: "dock" });` (the dock's own useBus listener at line 106 then reloads it), and do the same at the end of approveAllClean (line ~343). pb_timeoff/static/src/js/pb_timeoff.js: import useBus (line 11) and in setup() (line 99) add `useBus(this.env.bus, "pb:approvals-changed", (ev) => { if (ev.detail && ev.detail.from === "dock") { Promise.all([this.kit.refresh(), this._reloadKpis()]); } });` so the list, tab counts and chip re-read only for decisions made in the panel (its own decisions already refresh it).

### R5-25 (vi_off, should-fix)

**Where on screen:** practice copy :8185/bizapp/action-pb_workforce (Nhân sự > Nghỉ phép > Tổng quan), signed in as hoa, Vietnamese at 1280 px

**Shown:** After pressing the green tick on a card in the right-hand panel "Chờ bạn xử lý" (Needs you), the panel itself drops from 2 to 1 and the toast says "Đã duyệt · Lan Nguyen", but the main list "Hàng chờ phê duyệt" does not change: the tab still reads "Đang chờ duyệt 3", the approved request is still listed as "Đang chờ duyệt" with live "Phê duyệt" / "Từ chối" buttons. Still the same 12 seconds later, no page reload. A later bulk approve then reports for that card "Đơn này không còn chờ duyệt."

**Expected:** The main approval list and its counts refresh straight after a decision made in the Needs you panel, the same way the panel now refreshes after a decision made in the list (this is P1 in the other direction).

**How to reproduce:** Have two sick leave requests waiting for hoa. Open Time Off. In the right-hand panel press the tick on the first card. Watch the main list and the "Đang chờ duyệt" count for 10 seconds.

**Cause (second checker):** `pb_mission/static/src/js/pb_dock.js`:537 — Reproduced at 1280, hoa, Vietnamese. With 2 sick leave requests waiting, pressing the tick in the right-hand panel gave the toast "Đã duyệt · Lan Nguyen" and the panel went 2 -> 1, but the main list still showed all 3 cards as "Đang chờ duyệt" with live buttons and the tab still read 3, unchanged 13 s later. Cause: the dock's _afterAct (lines 521-541) only reloads the dock; it never fires pb:approvals-changed, and pb_timeoff.js only fires that event (lines 569, 637), never listens. The uncommitted work added the event in one direction only (list -> panel); the panel -> list gap was already there at e01565cef.

**Smallest fix proposed:** In pb_dock.js _afterAct (and after approveAllClean) call this.env.bus.trigger("pb:approvals-changed", { from: "dock" }) on success; in pb_timeoff/static/src/js/pb_timeoff.js setup add useBus(this.env.bus, "pb:approvals-changed", (ev) => { if (ev.detail?.from === "dock") Promise.all([this.kit.refresh(), this._reloadKpis()]); }) so the list does not reload twice for its own decisions.
