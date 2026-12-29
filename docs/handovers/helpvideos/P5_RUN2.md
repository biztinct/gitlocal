# P5 run 2 (orchestrator, 27 Dec 2026)

Office seed: OK twice, identical. English recordings: approve-leave PASS (69 s), run-a-pay-run PASS (78 s),
add-an-employee FAIL at step 13, close-the-time FAIL at step 10, both "page.waitForResponse: Timeout 20000ms".
Failure pictures (look at them): <scratchpad>/fail_hire.png and <scratchpad>/fail_close.png

What the pictures show:
1. A first-visit pop-up "Welcome to Payobook · Want a 2-minute look around first? · Watch the tour / Later" sits in the
   middle of the screen, and a tip bubble "Point to (i) or a dotted label for help. Click to keep it open. · Got it" sits
   at the top. They cover the screen and very likely sit in the two PASSING videos as well. Find where each one's "seen"
   state lives (user setting, record, or browser storage) and make the practice officer start with both already
   dismissed, the way a person who has used the product for a week would: server-side state in the office seed,
   browser-side state set by the kit before the first recorded frame. Do not hide them with CSS. Then make the kit FAIL
   a wide recording if either pop-up (or any other coach / tour overlay) is visible at any step, so this cannot slip in again.
2. Add employee: the last step says "One more thing in step 6 · Some of your own fields are required. Fill them in
   step 6, then send." and the "Add Linh" button is disabled; step 6 "Welcome and first day" shows "1 of your own
   fields is needed". Find which required own field the practice company has in that step and decide from the code:
   if it is leftover demo configuration of the base copy, the office seed makes the practice company's form clean;
   if a normal company always has it, the case fills it on camera with a caption. Also the right panel says
   "PAID BY · No pay scheme yet": give the practice company's country a proper pay scheme for the three people in the
   office seed if that is how a set-up company looks, so the video shows the normal case.
3. Close the time: the click on "Lock week & send to payroll" got no response within 20 s; likely the pop-up took the
   click. Re-check after 1. The right-hand "Needs you" panel shows Lan's waiting sick leave: fine, leave it.

Never commit. "Odoo" never in visible text. Append to P5_OFFICE_REPORT.md under "Run 2".
