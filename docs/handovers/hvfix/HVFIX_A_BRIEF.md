# HVFIX A: employee pages ("My Payobook", /my)

Read `HVFIX_COMMON.md` in this folder first. Your modules: `pb_me_portal`, `pb_me_portal_website`,
`pb_ess_workforce`, `pb_time_hub` (portal parts), `pb_ask_hr`, `pb_me_tax`, `pb_pay` (portal parts), and other
`pb_me_*` employee-page modules. Not the back office.

| # | Fault (seen on a phone, 390 px, as an employee) |
|---|---|
| A1 | Indonesian, after clocking out: the message reads "Anda kehabisan waktu" (you ran out of time). It must say the person has clocked out. Check the clock-in message too. |
| A2 | Payslips list: the "View" button is "Chế độ xem" (vi) and "Tampilan" (id), i.e. the noun. Must be "Xem" and "Lihat". Check that the fix does not change other places where the noun is right (separate msgid context or its own term). |
| A3 | My Overtime list: the status shows the raw word "Submitted" in all three languages. Show translated plain labels for every status. |
| A4 | Public holidays page (`/my/...` from More): not translated at all, and **an employee also sees holiday calendars that belong to other companies in the same database**. Show only holidays that apply to the employee's own company (and their work location or calendar if the page already has that notion). This is the most important fix here: add a test with two companies. |
| A5 | Still English on vi and id screens: "Done" (Requests tab), month and day names in calendars and date pickers that the pages draw themselves, Ask HR topic names, "Clock-in / Clock-out" in the timesheet, "Gross" and "YTD" on the tax page. Find each source and make it translatable and translated. |
| A6 | Vietnamese Home greets by family name ("Nguyen") instead of the given name ("Lan"). Vietnamese names are written family name first in Vietnam but this practice person is stored as "Lan Nguyen". Find how the greeting picks the word; if it assumes "last word is the given name" for vi, make the rule safe (for example use a first-name field if the employee record has one, else the full name) and describe the rule in the report. |
| A7 | Dates appear in three styles across employee pages (2027-01-07, 04/01/2027, 01/07/2027). Use one helper that formats dates by the page language, in a friendly unambiguous form (for example "7 Jan 2027", localised), everywhere the pages print a date themselves. Leave native date inputs alone. |
| A8 | On a phone the My Timesheet and My Overtime tables are cut off at the right edge. Make them fit or scroll inside their own box with a visible hint; no page-level sideways scroll. |
| A9 | The language name "Bahasa Indonesia" is cut off in the top bar on a phone. |
| A10 | Home adds annual and sick days into one number ("39 days left"). Show annual leave as the headline number (or the first leave type the company marks as the main one, if such a setting exists) and do not add different kinds together. If no clean rule exists, put the choice in NEEDS and show per-type numbers. |
| A11 | Leave request form: the half-day label is repeated (the same words appear twice next to the half-day choice). Find and remove the duplicate. |

Letter for your report files: A.
