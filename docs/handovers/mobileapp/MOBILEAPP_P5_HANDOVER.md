# MOBILEAPP P5: hidden pay amounts, wording sweep, lessons

Start only when the orchestrator says P4 is committed. Read first: `MOBILEAPP_PROGRAM.md` (OP2), `MOBILEAPP_LEDGER.md`,
`MOBILEAPP_FACTS.md` (F3 Pay card, F8), all earlier reports. Work folder:
`/Users/adity/Documents/GitHub/gitlocal-worktrees/mobileapp`. Do not commit, push, deploy or start agents.

## A. Pay amounts hidden until tapped (phone width only, below 768px)
- Where: the Pay card on the Home (`pbme_card_pay`, `pb_me_portal/views/portal_templates.xml`), the list on
  `/my/payslips`, and the payslip page `/my/payslips/<id>` (find its template in pb_me_portal; amounts in the summary
  and the lines). Desktop is unchanged.
- Behaviour: amounts render as "••••••" with the real text kept out of sight (`aria-hidden` real value + a visually
  hidden "Amount hidden"), and one button per page: "Show amounts" / "Hide amounts" (icon `eye` / `eye-off`, min 44px).
  The choice is remembered for the browser session only (sessionStorage), so a newly opened app starts hidden.
  Without JavaScript amounts show as today (hide with a class that JS adds on start, so there is no flash of hidden
  content without a way to show it).
- Mark amounts with one data attribute (`data-pbme-amount`) in the templates; one Interaction does the rest.
  PDF downloads are untouched.

## B. Wording sweep on the employee pages' browser tab titles
- Page titles such as "My Documents (ESS)" contain jargon. Find every `/my` page title in pb_me_* and
  pb_ess_workforce templates/controllers that contains "(ESS)" or "ESS" and remove that part (keep the plain name).
  Update vi_VN / id_ID entries. Do not rename technical ids.

## C. Back arrow goes where the person came from
- P1's back arrow always links to `/my/more`. Keep the link as the fallback, but with JavaScript use `history.back()`
  when the previous page was a same-origin `/my` page (document.referrer check) — verify what P1's `appbar.js` already
  does and finish it; add a Node test.

## D. Lessons (pb_learn)
- All lessons live in `pb_learn/static/content/learn_content.json` (bilingual en / vi in one file); the guide truth
  tests are `pb_learn/tests/guide_truth.py`, `test_guide_truth.py`. No lesson covers the employee Home or its clock card today.
- Add ONE short lesson for employees, following the structure of the existing employee-portal intent
  (`intents/58`, about lines 10918-10953): "Use the employee pages on your phone" — put the app on the home screen,
  clock in and out, the five icons, turn on alerts, what happens with no signal. Easy English + Vietnamese. Follow
  the file's conventions exactly and keep its tests green. If the structure does not allow an employee lesson
  without engine changes, do not force it: say so in the report.

## Tests
Node tests for the amount toggle and back arrow; source tests that every amount on the three pages carries the data
attribute; title sweep test (no "ESS" in any `/my` title); existing suites of touched modules still pass.

## Files in scope
`pb_me_portal/**`, `pb_me_portal_website/**`, `pb_ess_workforce/**`, other pb_me_* modules ONLY for the title sweep,
`pb_learn/static/content/learn_content.json` and its tests. Version bumps for every module touched.

## Report
`docs/handovers/mobileapp/MOBILEAPP_P5_REPORT.md`, 300 words or fewer.
