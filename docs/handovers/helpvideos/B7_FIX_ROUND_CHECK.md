# HELPVIDEOS batch 7 (Across areas) — fix round after the independent end-of-batch checks

Branch `hv-batch7`. Worker edits files only: never commit, push, deploy or run the app. Standing rules: the word
"Odoo" never appears in anything a user can see or hear; easy English; vi and id for every new or changed
user-facing string, in entries that really load (`.pot` source reference; `TestTidy3Vietnamese`); reuse Payobook
components; bump each touched module's version; a test per product fix. Do not touch approval, pay or access rules.

## A. Must fix

1. **Audit screen shows UTC times and wrong days (older product fault, live today).**
   `pb_audit/models/pb_audit_console.py`: `_row` prints stored UTC values unconverted (also near lines 616 and 677);
   the "events today" tile treats local midnight as UTC; `_todayStr` in `pb_audit.js` uses the UTC date. In Vietnam
   every time is 7 hours early, the day is wrong before 07:00, and the tile read 0 above a list of 14.
   Show every time and day label in the reader's time zone (user's tz; fall back to the company/practice zone the
   module already uses, then UTC), and turn every day filter, day group, "today" count, chart bucket and date
   range into correct UTC bounds from local midnight to local midnight. Same rule for anything exported or
   downloaded from this screen. Display and filtering only: never alter stored audit records, their order, seal
   or hash, or who may read them. If a printed value feeds a hash or an evidence check, leave that input as it is
   and convert only for display. Server tests: Asia/Ho_Chi_Minh, Australia/Sydney (daylight saving) and
   America/Los_Angeles, events just before and after local midnight, tile = list count, range filter edges.
2. **approve-several-from-the-inbox, last caption** says both trips left your queue while "All I can see" still lists
   one (it now waits for the next approver). End on **My approvals**, where the claim is true, and outline its proof.
3. **Chosen month dropped on the second government filing.** `pb_govt_reports` `filing_flow.js`: after choosing March
   2026 and opening a filing, (a) the "Back to Filings" chip and then another tile, and (b) Back inside the form and
   then another filing both open on the current month. Keep the chosen month on both routes. Keep the one-filing
   behaviour, an edited end date, and the default month.
4. **Tax-return tiles ignore the chosen month** (same fault, `openForm` passes only the form id): 05/KK-TNCN with
   February 2026 opens on June 2026. Open the period that contains the chosen month; if none is available, say so
   plainly and do not silently show another period.
5. **Broken offline test** from commit 408eef390: the announcement case now calls `selected.elementHandle()` and
   `waitForElementState('hidden')` (the audience button must leave before the timing one is shown). Keep the wait,
   teach the stand-in in `tools/help-video/test/b7-across.js` about it, and run the WHOLE set:
   `node --test pb_help_videos/tests/*.cjs tools/help-video/test/b7-across.js`.

## B. A user would trip on it

6. Filings video withheld from a payroll officer (`pb_hr_payroll_base.group_payroll_base_officer`) who can open and
   use all nine tiles: the side-menu item is hidden for that role, but the screen's gate (`FILINGS_GATE`,
   `_require_officer`) allows it. Offer it to whoever passes the screen's real gate, to nobody else.
7. Search gaps (add phrases and corpus lines; do not steal from existing guides, and generic "approve a request" must
   not beat a more specific leave/overtime/time/pay guide): "How do I approve a request?", "duyệt yêu cầu", "setujui
   permintaan", "send back a request", "approve a business trip", "build a report", "export payroll to excel",
   "download the salary report", "lập báo cáo bảo hiểm", "file social insurance report", "buat laporan BPJS", "how do
   I close an HR question". And "how do I see the answer to my HR question" must not offer the HR staff guide.
8. Announcement studio (`pb_me_portal_comm/static/src/backend`): announcement title in the dark portal preview is
   dark on dark navy (need 4.5:1); "Preview audience" looks blank; "Item so far" has no padding; after publishing
   it still says "Ready to publish". vi success text "Xuất bản lên bảng tin nhân viên" is an instruction: it must
   say it HAS been published.
9. Government report result: "The file is made when the route says yes" and its vi "khi tuyến đường nói có" (road!).
   Say it plainly (the file is made once the request is approved). Fix the garbled vi line "Các tham số khác của 22
   thuộc về…". Three field labels are Vietnamese on the English screen ("Phương thức đóng" and two others).
10. Inbox trip details: dates sit under the heading "What it is expected to cost" / "Chi phí dự kiến". Put dates
    under a correct heading. Do not change what is saved or approved.
11. vi labels: Audit "Diễn viên hàng đầu" (film actors) for Top actors, "8 PRESENT", "events"; Payroll Results "Kết
    quả mở" → "Mở kết quả", "NHÂN VIÊNS"; PayAI half-English greeting; Ask HR search hint.

## C. Video wording and practice data (then re-recorded)

12. answer-an-hr-question: drop "Practice email stays off" (contradicts the chosen option).
13. check-an-expense-claim: "Compare this amount with the receipt", but no receipt can be opened from that drawer.
    If a receipt is attached and the product has a way to open it, show that; otherwise reword, and list the missing
    link in B7_NEEDS.md. The English date shows as 01/02/2027: use an unambiguous practice date (day above 12), here
    and in build-your-own-report and ask-payai-for-a-report.
14. see-who-changed-something: outline the whole source list, not its first item; remove the reverse job change left at
    the same minute by the practice data; explain or avoid "Job Title on Jan 1, 2025". Re-check captions against the
    corrected times.
15. ask-payai-for-a-report: give the practice company an invented logo (grey "Your logo" placeholder shows above the
    title); outline the figure as well as the name; at least two departments; drop "This example works with AI off".
16. download-the-payroll-report: say that "Open results" appears when you point at the card; end on proof of the file.
17. Trim the silent gaps over 8 s in check-an-expense-claim, approve-from-the-inbox, answer-an-hr-question.

List only (B7_NEEDS.md): other English on Vietnamese back-office screens (owner priority there is "basic"); "This one is
finished." after sending back; the phone player covering the lower part of Close.

Append a "check fixes" section to B7_ACROSS_AREAS_VIDEOS_REPORT.md: per item what changed, files, versions, tests, whether
the seed changed, and exactly which takes to re-record. Finish with a short summary.
