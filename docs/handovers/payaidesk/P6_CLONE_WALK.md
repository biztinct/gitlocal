# P6 — walk of the release candidate on the private server copy (HEAD 5e91b2bf9)

**Verdict: GO.** No blocker found. One small translation fix is worth doing first.

## Walked (1440 and 390 px, headless DevTools Chrome, `claude_clone`)
Home, Approvals, Time, Time off, Employees, Pay runs, Settings (styled, no sideways scroll at 390);
Screen guide on Time and Approvals; Desk on/off; stuck and finished requests; ticket with black-out;
AI providers "PayAI Desk" group (saved; off removes the switch); Add Ticket without the Desk; Tickets list;
Vietnamese (ticket #3 end to end at 390); portal employee (no switch).

## Quotes
- Stuck: "This is stuck because there is nobody to ask yet." / "This needs a set-up change by the support team." / Raise a ticket, Not now.
- Same record, "how do I change who approves this": the same quiet card, no steps.
- Finished record: "Hoa Tran turned this down on Fri 16 Oct, 11:19." / "What I found (6)" / "Did this answer it?"
- Finished record, how-to: "I have no answer for that here. While the Desk is open, PayAI only looks into this record."
- "Ticket #1 created. You will see the reply in Helpdesk." Requester's ticket view shows no fix; the stored support note has it.
- VI: "Yêu cầu này bị kẹt vì chưa có ai để hỏi." / "Đã tạo yêu cầu hỗ trợ #3. Bạn sẽ thấy câu trả lời trong Helpdesk."

## Defects
SHOULD FIX
1. AI providers, Vietnamese, both widths: "Set the API key, model and limits for OpenAI or another provider." stays
   English. The new line in `pb_settings/i18n/vi_VN.po` is missing from `pb_settings.pot`, so it is dropped on load.

POLISH
2. Inbox 1440: the round Desk button hangs half outside the row's right edge.
3. Time, drawer: two amber strips with two solid "Show" buttons (greeting and Screen guide card).
4. Ticket pictures: the small help "i" buttons come out as empty circles.
5. Time opened by its own direct address (not Workforce > Time): guide head has no tab name. Via the menu it does.

For the owner (design, not a fault)
6. "Close the Desk and ask PayAI" leads to the normal how-to answer, with full settings steps.

Not caused by this release
- Pay runs stayed on grey boxes for the test administrator (no Formula right; "not allowed to access ... hr.formula.config").
- Time > Exceptions at 1440 with the drawer docked is squeezed. Inbox search placeholder is English in VI.
- 500 errors for logo/favicon: the copy has no picture files. Portal `/my/helpdesk` is "Forbidden" for this employee (no ticket access).

## Not walked
Real AI; support-team view of the suggested fix; Vietnamese lessons; a manager/HR (non-admin) login; keyboard and
contrast measures; 768/1280; Time off queue has no Desk button (known).

## Changed on the copy (test data only)
Admin and `e1.ui.employee` given a throwaway password, then deactivated with password cleared; admin given Formula
Manager; `pb_learn.guide_enabled` = 1 (**it was off: without it "Screen guide" shows the old Explain card — check the
switch on the live databases before telling the owner the new guide is visible**); two open attendance rows
(21, 22 Dec); tickets #1–#3. Tunnel closed, screenshots deleted, service left running.
