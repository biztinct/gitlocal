# P5 fix round after three independent frame reviews (en, vi, id), 28 Dec 2026

All 12 recordings pass the kit's checks. Three fresh reviewers each looked at two frames per caption (at 35% and 90%
of the caption's time). No pop-ups, no "Odoo". Verdicts: approve-leave good; close-the-time good in en, usable in
vi/id; add-an-employee FIX FIRST; run-a-pay-run FIX FIRST. Same rules as the brief (no commit, no CSS hiding, no
product changes, "Odoo" never in visible or spoken text).

## A. One cause behind most findings: the click happens too early in its caption
The caption says "click X", the click fires early, the screen moves on, and for the rest of the caption the viewer
sees the next screen and never sees X. In every wide case make each step run in this order: caption starts → pointer
moves to the target → orange outline on the target for the reading time → click as the LAST thing in the caption →
wait until the next screen has settled → next caption starts. Add a kit check per step: the target is visible and
outlined at 35% and at 85% of the caption's time; fail the recording otherwise. Reported places:
- add-an-employee captions 3, 8, 13, 15 (the "Next: …" buttons and "Add Linh" are never seen; 15 shows "Sending…" and a
  logo loader instead), caption 12 ("Prepare the contract letter" not yet on screen in the first half, already off in
  the second half).
- run-a-pay-run caption 4 (the click lands on blank card space, not on the run's name, and nothing is outlined; in id
  the click pulse appears on "Open Workforce › Close"), caption 10 (the press on Submit for approval is not seen).

## B. Explanation steps need an outline too
When a caption explains something on screen, outline that thing and put the pointer beside it:
- approve-leave captions 2 to 9: status, leave type, dates, balance, team note (pointer currently rests on the avatar).
- close-the-time 3 (week number), 6, 7 (Overtime is mentioned but only Bonus hours is outlined), 9.
- run-a-pay-run 2 (dates), 3 (headcount "3 people").

## C. Per-case fixes
- add-an-employee: frames around captions 10 and 11 show the whole app pushed up (top bar and breadcrumb cut off, a
  blank band of 100 to 145 px at the bottom). Your scrolling scrolls the document instead of the form's own scroll
  area. Scroll only the inner scroll container; add a check that the top bar stays at y = 0 in every step.
  Caption 6: a fading toast lies over the pay cards; wait for toasts to go before the caption starts.
  Caption 15 wording: en "No approval is needed here, so the person is added straight away." (vi, id to match).
  vi caption 17: "Sau này, hãy tạo tài khoản cho Linh trong Quyền truy cập." id caption 11: "Biarkan pilihan akun masuk tetap di Belum."
- run-a-pay-run: after Submit for approval a full-screen "Opening your workspace" loading page is recorded (caption
  10, second half) and caption 11 starts before the card is back. Find out from the product code why the whole app
  reloads after submit; report it as a product finding if it is a full page reload. In the video keep the loading
  page as short as the product allows and start caption 11 only when the card with "With Bao Do" is visible and
  outlined. The run is submitted while warnings say four attendance weeks are not closed: either make the office seed
  close those weeks for the practice company (preferred, so the normal case is shown) or add one caption that says
  what the warning means. id caption 4: use the words the screen shows for a pay run.
- close-the-time: caption 2: the screen has only a "<" arrow, no "Previous week" words: say "the arrow" (three
  languages). Frame 2 at 35% shows the new dates with the old week's content: wait for the week to load before the
  caption continues. Caption 6 says "our three people" but no headcount is on screen: reword to what is visible
  (120 regular hours). Caption 9: say "unlocked" as the screen does. vi: the menu says "Chốt kỳ", the heading says
  "Đóng tuần": use each exactly where it is pointed at; caption 8 "Làm thêm giờ" as on screen. en caption 4 "Fix
  those first." The VTT for caption 10 contains "&amp;amp;": the ampersand is escaped twice; fix the VTT writer and
  add a test.
- approve-leave: caption 10 says "the tick marked Approve" but the tick has no visible word: say "the green tick"
  (three languages) and outline it.

## D. Add to P5_OFFICE_REPORT.md under "Product findings from the review" (do not fix)
Leave queue: ISO dates (2027-01-21); "1 d" / Indonesian "1 h" reads as one hour; "Approved this month" tab cut off;
approve and refuse are icons only. Close week: side panel says "No reports… Approvals arrive here when someone
reports to you" above a waiting approval; the sticky summary bar cuts off the top of both columns; "Approve as…"
clipped; Vietnamese translations that are wrong ("Cú đấm thiếu" for missing punch, "khả năng chịu đựng" for
tolerance, "Sửa chữa tất cả đã được quyết định", "7 ngày đã được mở khóa", "Tuần này sạch sẽ"); the close-week and
pay-run screens are almost wholly English in Indonesian. Add employee: three date styles; pay line names and "Shuttle
route / Uniform size" in English; "no clocking · late rule: Worker"; the done page still says 5 of 7 steps. Pay
runs: stage labels overlap and are unreadable; "Attendance te…" cut off; "1 pay runs"; "Pada Bao Do" should read like
"Menunggu Bao Do"; **Employer cost shows ₫0 on the pay run while Add employee shows a company cost of 19,030,000 for
one person: check which is right and say what the code does.** "Ask PayAI" button covers text and buttons on all four
screens.

Offline tests must pass. Append what you changed to P5_OFFICE_REPORT.md under "Review fix round".
