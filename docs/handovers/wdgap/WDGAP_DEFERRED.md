# WDGAP — items left for later (owner asked to keep track, 2026-11-15)

The owner chose speed on 2026-11-15: steps built side by side, ONE go-live per step,
owner questions asked up front per step. The items below are deliberately NOT built now.
Nothing here is dropped; each is to be offered back to the owner when the core steps
(5, 6, 8, 9, and the kept parts of 7 and 10) are live. Add to this list whenever a
builder or a deploy defers something; never remove a row without the owner's word.

| # | Item (owner's words) | From step | Deferred by | Why / pick-up note |
|---|---|---|---|---|
| 1 | Right numbers in every country (country tax and insurance numbers) | 1 | Owner 2026-11-14 | Postponed at programme start. Do not touch `pb_pack_*` (ledger D2). |
| 2 | Government paperwork and bank files | 2 | Owner 2026-11-14 | Postponed with step 1. Other-country bank files may proceed if asked. |
| 3 | Copying back-ups off the server | 3 | Owner 2026-11-14 | Nightly back-ups stay on the same disk until then. |
| 4 | Phone app / installable My Payobook with alerts | 7 | Owner 2026-11-15 | My Payobook keeps working in the phone browser. |
| 5 | Thai, Malay, Khmer and Hindi screens | 7 | Owner 2026-11-15 | Until a customer needs one. English, Vietnamese, Indonesian stay. |
| 6 | E-learning player for bought packages + supervisor sign-off for on-the-job training | 9 | Owner 2026-11-15 | Learning stays as it is today. |
| 7 | Form builder / customers add their own fields (Form Studio) | 10 | Owner 2026-11-15 | Already paused; design exists (memory `formstudio-program`). |

Small leftovers still owed (not deferred by the owner — to be folded into a later batch):
QA-login click-through of the QF/PR/W2 screens on payobook.com; Explorer Excel file name
shows "department_id"; reports' year-to-date still on the calendar year (should follow
"Tax year starts in"); exit-board line and Benefits tab for benefits; two-step sign-in for
My Payobook; late-payment reminder for fund payments; Vietnam's three insurance funds
joined by hand; take-home calculator for many people / net-basis contracts.

## Owner questions collected from builders (ask as cards when the owner is present)

- S5-C shifts: (1) leave public holidays empty by default? (2) skip people near their overtime limit? — built as "yes" to both (same as Copy week).
- S8-A pay scales: (1) build the "raise the whole scale in one request" stage next? (2) people paid above their step when a scale rises: keep pay (built default) or same % rise? (3) "Build from a total" on Hiring offers too?
- S5-A leave kinds: (1) many kinds show "no pay decision yet" (73 on test copy): leave / hide other countries' kinds / clean up before go-live? (2) India figures are placeholders (state by state): offer with warning or hide? (3) leave year = calendar year; any customer need another? (4) Singapore sick leave simplified starter OK? Also: phone width not checked visually.
- S5-B time into pay: (1) should file-paid schemes take approved overtime and confirmed minutes from Payobook? (2) late minutes counted from start time or only beyond grace minutes? (3) rounding of suggested overtime? (4) pay/time-off choice inside the Approvals inbox? (5) whoever accepts a suggestion cannot approve it — keep? (6) should employees see their own late minutes?
- S6-A my details: (1) should HR's own bank screen also use the one-second-person route? (2) is the agreed monthly salary the right figure on the salary certificate? (3) bank-store disagreement list per database → which record is right (run check ×5 before Step 6 go-live)? (4) who writes rize's privacy notice? Also: My details/Certificates tiles sit under "More" (moving to "Me" needs another module's test edited); certificate PDF download not checked locally — check at go-live.
- W2-D2 back pay: (1) take PART of a month when the whole month does not fit? (2) leaver's back pay into their final payslip? (3) keep single Head of pay sign-off? Not done (other builders' screens): "Back pay for past months" block on My Payobook payslip page; pay-run chip "Includes back pay for N people"; Insights + custom payslip layouts read back pay inside the item's own figure.
- ANSWERED 2026-11-16: shifts ×2, scale rise (build next = S8-D), above-step — see rulings file.
- S9-B (ask on cards after resume): (1) small companies: many report figures incl. yearly turnover show "Hidden" — acceptable? (2) joiners/leavers by quarter not month — acceptable? (3) pre-fill VN/ID conduct country notes after a legal check, or leave to HR? (4) build a formal appeal step and a sign-off before a decision is final?
- S9-B final (ask on cards): also (5) administrators stay out of conduct cases until named (as built)? and "no monthly headcount line, only start/end of year + quarters".
- S5-F (ask on cards): employee sees manager's note on an excused late arrival? part of a month from a leaver's final payslip?
- S6-B (ask on cards): internal movers still asked for papers (ID, certificates) at offer time — turn off for internal moves?
- S8-D (ask on cards): (1) yearly Pay Review applies at once — also wait for its start date? (2) extension copies the Vietnam contract kind (not the trial flag)? (3) Contracts "Renew" should link new→old so the fixed-term count sees it (some staff may then show red)? (4) scale rise also raises grade allowances? (5) people who lost allowances at earlier renewals: add back by hand or leave?
- S9 deploy (ask on cards): add Sudima to the nightly backup (currently 4 sites only)? closed-survey answers stay in backup copies 7 d (30 d rize) — acceptable?

## Added 2026-11-18 (Step 2)
- Malaysia / Thailand / Cambodia paperwork and fund files (owner chose ID, VN, IN, SG only).
- Named-bank upload layouts (BCA, Mandiri, BNI, BRI, HDFC, ICICI, DBS, OCBC, UOB): none publishes its format; needs each bank's template from the customer. Rize's Indonesian paying bank still unknown.
- Singapore: apply to IRAS as approved software to send files directly; Appendix 8A/8B.
- Vietnam: official XML for the tax office's software; official numbered certificates (YE2 = information copy for now); a filed 05/KK declaration from an adviser to confirm line numbers.
- India: FVU/TRACES file itself (we give figures to the return preparer).
- Samples wanted from Rize finance: one uploaded file per Indonesian and Indian fund (names blanked); how many CPF submission numbers Rize Singapore uses.

## Added 2026-11-19 (Form builder)
- Split pay reports (Insights) by a customer's own field — needs a change inside the reports module; owner: later.
- Side panel and Home "paid with bank" still read the old Bank box; move to the approved account, then remove the Bank box.
- Per-company scoping of own fields (today a field exists for every company in the site).
