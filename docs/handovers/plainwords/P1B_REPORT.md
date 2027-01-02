# PLAINWORDS — P1b report (every field reachable at its label)

Branch `plainwords`, worktree `gitlocal-worktrees/plainwords`, base `cb238e132` (the P1b handover commit).
Built, tested and walked by Opus 2026-12-06. Not pushed, not deployed, no manifest versions bumped, no rebase.

**Result: 98 of the 99 fields can be pointed at on their screen** (hover with a mouse, Tab with a keyboard,
tap the (i) on a phone), in English and Vietnamese. 78 show in the screen's normal state, 20 only in a
particular state (a tab, a view, an open request, a warning that the demo data does not have). **One is not
on screen at all:** Run payroll › "What should these values do?" — on this database the add-on that installs
templates (`pb_payroll_templates`) removes that question and moves the choice after computing (open item 1).

## 1. Scope

| Item | Result | Notes |
|---|---|---|
| S1 Targets | done, 3 additions | `labels` (more spellings, `{n}` = a number with its currency sign) and `target` (inside the anchor, or page-wide with `:root `) through `_field_cards` (`_place_keys`, both spellings whatever the language, as `columns`). Every place marked (cap 60), idempotent, removed when the list changes; the open card moves to the place pointed at. **Additions:** `info: False` (mark a chip / tab / button itself, no (i) — used on 17 fields; the handover's "tiny chip" rule needed a switch); the anchor counts as its own label when it is a button / header that carries the words (People › Contract); the card is placed by the label's words, not its block (W16). Truth gate checks the three keys (`help_key_errors`). |
| S2 All 14 screens | done | 17 manifests (approvals + matrix, and three formula studio screens, sit in two modules). Table in §4. |
| S3 `?` back to PayAI, one-time hint | done, 1 deviation | `?` opens PayAI everywhere (Guide on or off); "Show field help" stays in the More menu, without the `?` badge. Hint: "Labels with a dotted line have help. Point at one." / "Nhãn nào có gạch chấm bên dưới là có trợ giúp. Hãy trỏ vào một nhãn." + Got it / Đã hiểu; per user (`pb_learn.fieldHelpHint.<uid>`, try/catch); ends on Got it or the first card opened; not with the Guide off, not while a lesson or walkthrough is in front. **Deviation (walk):** it sits ABOVE the first dotted label, not below — below it covered the label's own box (W17). |
| S4a Drop `fill` from the dates | done | `example_short` kept; "Use the example" no longer appears anywhere (walk: From at 390 px, no button). |
| S4b Stale pin `test_09` | done | now `this._movedHTML(opts || {})`. |
| S4c Keyboard on the disabled People tiles | done, works as it is | Tab reaches the (i) inside the disabled Monthly wage and Payroll-ready tiles and Enter opens the card (walked with real keys); a real mouse click on it opens the card too. Caveat: the screen reader tree reports that (i) as "disabled" (it inherits the tile's state) — moving it out of the tile would change the product layout (W1). |
| S4d Unsure items settled | 3 settled, 1 corrected | §6. |

## 2. Tests

Node (local, node 24):

| Suite | Base (`cb238e132`) | After |
|---|---|---|
| `field_help.test.mjs` | 145 / 0 | **198 / 0** (+53: T10 finder, T11 places / keyboard / touch, T12 hint; 3 old checks changed, §3) |
| `guide_panel.test.mjs` | 127 / 0 | 127 / 0 |
| `calm.test.mjs` / `calm2` / `lesson_panel` / `library` | 95 / 109 / 118 / 107 | same, 0 failed |
| PayAI `client_fix` | 67 / 1 failed | 67 / 1 failed (the known `arrivalSuite crashed`) |
| PayAI `gaps_doors` / `onechat_oc2` / `oc3` / `rich` | 10 / 167 / 266 / 90 | same, 0 failed |

Python `pb_learn/tests/test_plainwords_p1b.py` (new): T2 `_field_cards` passes `labels` (both spellings) /
`target` / `info`, absent otherwise; T3 all 99 fields have an anchor or a target, the gate checks the new keys,
coverage line 99 / 99; T4 `?` is PayAI's, the hint's words EN + VI, storage guarded, the dates have no `fill`,
no brand word in the finder. Offline stub run: 5 / 5 pass (T2 needs the database); on the base code test_03,
test_05 and test_06 fail.

Truth gate offline (`truth_offline.py`): **13 errors on base, 13 after, identical list**; coverage
`ALL: 99 of 99 fields have plain + example (100%)`. `check_field_text.py`: 0 hard failures (7 known warnings).

### 2b. On a throwaway clone (server `Payobook19v2`)

Clone `pwords_p1b`: `pg_dump payobook --exclude-table-data=hr_payslip_line` into a TEMPLATE database; jobs,
mail and the AI connection off and every `*api_key*` blank before odoo-bin ran (checked 0 / 0 / 0 / 0;
employees 4,585 = live; Guide switch True). Staged from `git archive` (branch `HEAD` / base `cb238e132`): the
15 modules this phase touches as full modules first in a private addons path (the server's copies of those
modules were checked hash-identical to the base except the branch's own files), plus static-only copies of
five neighbours for the node suites. `-u pb_learn` exit 0, 0 errors. Own ports 8441–8446. No release ran
during the work (last deploy-notes line DONE 2026-12-05 06:38 UTC).

| Chunk | Branch | Base (`cb238e132`), same clone |
|---|---|---|
| pb_learn part 1 (20 classes) | 294 · 1 failed · 1 error | 294 · 1 · 1 |
| pb_learn part 2 (20 classes incl. TestPlainwordsP1 + P1b) | **151 · 3 failed · 0 errors** | 145 · 4 · 0 |
| /pb_payruns … product-module suites | **NOT RUN** — only pb_learn is upgraded on the clone, so those suites never load; the product modules changed only `learn_manifest.py` (plain data), covered by the gate and T3. | — |

**0 new failures; 1 fixed** (`TestPayaiCalmP2.test_09`, S4b). The 6 extra tests are TestPlainwordsP1b, all
passing; TestPlainwordsP1.test_00 ran the node suite on the server (node 18) and passed. Shared failures, in
code this phase did not touch: `TestComposer.test_03b`, `TestAnchorRegistry.test_05`, `TestGuideTruth.test_02` /
`test_02b`, `TestLearnrevP4.test_c1`. The gate's error list inside `test_02` is identical on base and branch
(18 lines). P1's two "modules absent from the stage" errors are gone because this stage carries them.

## 3. Old assertions changed (with reason)

- `field_help.test.mjs` T1: "the 17 new words" → 19 (P1b adds `fhHint`, `fhGotIt`).
- `field_help.test.mjs` T8: "? lights every label" / "? again puts the light out" / "? with Ctrl / Cmd / Alt"
  → "? opens PayAI (lights nothing, swallows nothing)", "PayAI already open: ? does nothing more"; plus "the
  menu item no longer shows a ? shortcut" (S3).
- `test_plainwords_p1.test_21`: `_onKey` no longer holds `this.guideOn && hasHelpOnPage()`; it now asserts
  `toggleHelpAll()` is gone from `_onKey` and the plain `?` → PayAI branch is there (S3).
- `test_payaicalm_p2.test_09`: `_movedHTML()` → `_movedHTML(opts || {})` (S4b; it has been failing on 19.1
  since `60ffe0885`).

## 4. Reachability — the 99 fields

Walked on the clone at 1280–1500 px with the English walk login; "VI" = also checked with the Vietnamese
login (card opened in Vietnamese, the label read as the Vietnamese screen draws it). "Hover" = the real
delegated listeners fed a pointer move and arrival; the card opened for that field (spot-checked with the real
Chrome pointer on Pay runs › Gross (VI), and with real Tab / Enter on People). How found: **w** words of the
column, **l** `labels`, **t** `target`, **a** a fixed anchor; "no (i)" = `info: False`.

| # | Screen › field | Where it is marked | How | Result |
|---|---|---|---|---|
| 1 | Pay runs › Where it is | each lane's title (Draft / Waiting for approval / Done), no (i) | t | reachable (VI) |
| 2 | Pay runs › Net pay | "Net pay" on every card (52 of 52) | w | reachable (VI) |
| 3 | Pay runs › Gross | every card's "800 people · gross ₫17.50B" line | t | reachable (VI) |
| 4 | Pay runs › People | the month's "800 people · 1 pay run" line | t | reachable (VI) |
| 5 | Pay runs › Figures do not add up | the card's warning "Figures do not add up (gap ₫…)" | l | only when a run's figures do not balance — none in this data; checked by putting the real warning line into a real card |
| 6 | Pay runs › payslips have no source data | "3 payslips … / 1 payslip has no source data" | l | only when a draft or waiting run has such payslips — checked the same way |
| 7 | Pay runs › Waiting on you | the route's bold "Waiting on you" | t | only on a waiting run where you are next — checked the same way |
| 8 | Run payroll › Payroll scheme | its label | w | reachable (VI) |
| 9 | Run payroll › Batch name | its label | w | reachable (VI) |
| 10 | Run payroll › From | its label | w | reachable (VI; 390 px tap) |
| 11 | Run payroll › To | its label | w | reachable (VI) |
| 12 | Run payroll › What should these values do? | — | — | **not on screen**: removed by `pb_payroll_templates` on this database (open item 1) |
| 13 | Run payroll › Coverage | the Pay data step's heading (with its chip once a file is in) | t | only on the Pay data step, which shows only for a scheme that reads a spreadsheet — none on this database; checked with the step's real heading inserted in the wizard |
| 14 | Run payroll › Need review | the result's "Need review" pill | t | after computing (real run: 500 payslips, 8 need review) |
| 15–20 | Employees › Not payroll-ready, Payroll-ready, Headcount, Running contracts, Expiring within 30 days, Monthly wage | the six tiles' labels | w | reachable (VI); the two disabled tiles by Tab + Enter too |
| 21 | Employees › Contract | the Contract button on each row (60, the cap), no (i) | w (anchor itself) | reachable (VI); pressing it still opens the contract |
| 22–28 | Home › Net pay, People paid, Average net per person, Total cost to the company, Payroll month by month, Needs you, Pay schemes | their labels | w | reachable |
| 29 | Approvals › Waiting for a decision (state) | each card's status badge (seven wordings), no (i) | l | reachable on cards that have a badge (1 "Stuck" card here); the column's own words are only the standalone page's title |
| 30 | Approvals › sent in by | every card (9) | w | reachable |
| 31 | Approvals › Due | cards with a due date (8) | w | reachable |
| 32 | Approvals › The facts… | the heading in an opened request | t | after opening a request |
| 33 | Approvals › Waiting for | cards waiting on someone (8) | w | reachable |
| 34 | Approvals › The route | each card's step strip (9), no (i) | t | reachable |
| 35–38 | Approval matrix › Process and route, Applies to, Status, Version | the table headers | w | reachable |
| 39 | Approval matrix › Needs people | the pill on each such row (3), no (i) | w | on rows in that state (3 here) |
| 40–44 | Time clocks › Attention, Numbers that match nobody, Punches on hold, Days missing a check-out, Machines | their headings | w | reachable (Workforce › Time › Time clocks) |
| 45 | Time › Timeline | its tab, no (i) | w | reachable (VI) |
| 46 | Time › Week Grid | the tab "Hours grid", no (i) | l | reachable (VI: the tab reads "Hours grid" in Vietnamese too) |
| 47 | Time › Exceptions | its tab, no (i) | a + w | reachable (VI) |
| 48 | Time › Import | its tab, no (i) | w | reachable (VI) |
| 49 | Time › Time clocks | its tab, no (i) | a + w | reachable (VI) |
| 50 | Time › Time-clock punches | the upload choice, no (i) | t | on the Import tab's upload step |
| 51–53 | Import › Lines, Matched, Errors | the batch list's column heads | w | reachable when there are batches (5 here) |
| 54 | Import › Status | the batch list's Status head | a + w | reachable |
| 55–59 | Payslips › Need review, Waiting for approval, Net total, Gross total, Salary breakdown | tiles, step chip, breakdown heading | w | reachable |
| 60 | Records › Person | the grid's first column head | t | reachable |
| 61 | Records › Review your changes | the Review button, no (i) | t | reachable (reads "Nothing to review yet" until an edit) |
| 62 | Records › History | the History button, no (i) | w (anchor itself) | reachable |
| 63 | Records › Undo | each History row's button (17) and the toast, no (i) | t | when the History panel is open (rows waiting for approval show "See the request" / "Cancel" there; the Undo text explains both) |
| 64 | Records › Export with data | ≥ 1,440 px: the Export button; narrower: the File menu's item | t / w | reachable (narrower: with the File menu open) |
| 65 | Records › Import a file | ≥ 1,440 px: the drop zone's words; narrower: the File menu's item | l / w | reachable (narrower: with the File menu open) |
| 66–67 | Pay review › Budget, Fairness | the meters | w | in an open review |
| 68 | Pay review › What stops approval | the blockers heading | t | in an open review that has blockers (1 here) |
| 69 | Pay review › Scores | the meter | w | in an open review with unscored people (2 here) |
| 70 | Statutory › Active insurance rates | the panel heading | a | reachable (VI) |
| 71–73 | Statutory › Employee, Employer, Ceiling | table heads | w | reachable (VI) |
| 74 | Statutory › Tax brackets | the panel heading | t | reachable (VI) |
| 75 | Statutory › Rate | table head | w | reachable (VI) |
| 76 | Statutory › Contributions | tile | w | reachable (VI) |
| 77 | Filings › Government Reports | the report-group headings (and the page title on the standalone page) | t | reachable |
| 78 | Filings › Tax returns | its group heading | w | reachable |
| 79 | Filings › Country | the country label | w | reachable (this company spans two countries) |
| 80 | Filings › Statutory filings for | the line under the title | t | only on the standalone Government Reports page — the Compliance hub does not draw it |
| 81–86 | Component treatment › Comes from, Report group, Pay role, Included in another total, Run signal, Value type | table heads | w | reachable |
| 87 | Connections › Component / read order | list head | w | reachable |
| 88 | Connections › Source order | the Source order button, no (i) | t | reachable |
| 89 | Connections › Sample value | list head | w | reachable |
| 90 | Connections › Contract storage | the Storage tab (its heading when open), no (i) | t / w | reachable |
| 91–92 | Connections › Value type, Pay role | the inspector's labels | w | on the Storage / Use in payroll tabs |
| 93 | Formula Engine › Component | "Components" (Cards view), the table head (Table view) | t / w | reachable |
| 94 | Formula Engine › Source / calculation | table head | w | Table view only |
| 95 | Formula Engine › Formula | the card's Formula label (Cards, also while editing), the Grid row | t / a + w | reachable |
| 96 | Formula Engine › Feeds from | the card's dependency line | a + w | reachable (Cards view) |
| 97 | Formula Engine › Value type | table head | w | Table view only |
| 98 | Formula Engine › Preview value | "Live preview" (Cards), the table head (Table) | t / w | reachable |
| 99 | Formula Engine › Appears on payslip | the toggle | t | in Edit › Full, or the Grid's bulk editor |

Counts: reachable in the normal state 78 · only in a state 20 (rows 5–7, 13–14, 29, 32, 39, 50, 63, 66–69, 80, 91–92, 94, 97, 99) · not on screen 1.

## 5. Browser walk (clone `pwords_p1b`, 127.0.0.1:8443 by ssh tunnel; Guide on unless stated)

| # | Check | Result |
|---|---|---|
| B1 | Every screen, every field (table §4), EN | pass — each field marked and its card opened on hover; 0 wrong cards |
| B2 | Vietnamese on 5 screens (Pay runs, Run payroll, Employees, Statutory, Time) | pass — every marked label found as the Vietnamese screen draws it, cards in Vietnamese |
| B3 | Real pointer | pass — Chrome's own pointer resting on Pay runs › Gross (VI) opened its card beside the label |
| B4 | Pay runs with every card open (52 cards; 108 places marked) | pass, no visible lag — one marking run **4.6 ms median** (3.9–4.8 ms) incl. clearing; 20 cards 2.7 ms. First version measured 18 ms (W13) |
| B5 | Pressing marked elements still works (W2) | pass — a lane title still filters the board (and again lets go); Contract still opens the contract; History still opens its panel; a tab still switches |
| B6 | Keyboard | pass — Tab reaches the (i) in the two disabled People tiles, Enter opens the card; a chip with no (i) opens on keyboard focus and closes on Tab away (node + page) |
| B7 | 390 px touch (Pay runs, Run payroll) | pass — `(hover: none)`; a tap on the (i) opened the card at 12–378 px; page width 390; no "Use the example" on From |
| B8 | `?` and Show field help | pass — `?` opened PayAI on Run payroll with field help on the page and lit nothing; More › Show field help lit the labels |
| B9 | One-time hint | pass after fix — shows by the first dotted label (VI words seen), Got it removed it and stored it for that person, the first card opened also ends it; fixed: it covered the scheme picker, then the label (W17) |
| B10b | Disabled button | pass — Chrome's own pointer on Records' disabled "Nothing to review yet" button opened its card |
| B10 | Guide off (switch off + walk-server restart, C15) | pass — no marks, no (i), no hint; `?` opened PayAI; no Show field help item |
| B11 | Console | clean — no errors or warnings on either walk page |

Screenshots were looked at in the session only (the browser tool may not write into the scratchpad, W20).

## 6. Unsure items from P2a, looked at on the running screen

| Item | Finding | Change |
|---|---|---|
| pb_pay: does the Vietnamese bar print "132triệu ₫" without a space? | Yes: "50triệu ₫ trên 100triệu ₫" | **Corrected** the Vietnamese budget example to quote the bar as printed ("132triệu ₫ trên 120triệu ₫"), like the English one quotes "132M ₫ of 120M ₫". |
| pb_clock: does "Fri 11 Dec" print in English on the Vietnamese screen? | Yes: "Mon 02 Nov 07:49" on the Vietnamese Time clocks screen | none (the Vietnamese text already quotes it in English) |
| pb_time_hub: the period review has no Vietnamese | Confirmed: the tab reads "Hours grid" on the Vietnamese screen | none (the Vietnamese help already says so) |
| pb_govt_reports: is the company line drawn inside Compliance? | No — only on the standalone Government Reports page | none; listed in §4 |

Still unsure (not settled by looking): approvals.applies and matrix.status "Draft" (no such state in the data),
approvals.state "Not sent yet", dashboard.needs_you's seventh chip, the formula studio notes, the pb_import,
pb_statutory, pb_payslip_review items — as listed in P2A_REPORT §3.

Noticed (not text, not changed): Pay runs' lane titles stay English on the Vietnamese screen (Draft / Waiting
for approval / Done come from the server untranslated); the stage help names them in Vietnamese, as the filter
panel does.

## 7. Deviations (with reasons)

1. `info: False` — a third manifest key (S1 named two): tabs, lane titles, buttons and badges needed "mark it,
   no (i) inside" without guessing from size.
2. The anchor as its own label (People › Contract, Records › History) — the words sit on the anchor button
   itself; no template edit possible (W1, W14).
3. `{n}` matches a number with its currency sign either side ("(gap ₫1,200,000)") — the server writes the gap
   with the symbol.
4. The hint sits above the first label (walk, W17).
5. A tap opens a chip's card on a touch screen when the chip is not a button (W15) — otherwise those places
   could not be reached on a phone at all; a marked button keeps its own job there (the field is in PayAI's
   Fields list).
6. `grid_studio.xml` joins the formula screen's `templates` so the gate can check the `grid-canvas` anchor
   (W19).
7. Commits carry `Co-Authored-By: Claude Opus 5.5` (the session's attribution rule), as P1 and P2a did; the
   handover named Fable 5.2.

## 8. Changed modules and release tier

| Module | What changed |
|---|---|
| pb_learn | field_info.js (finder, places, hint, touch / keyboard on chips, placement), coach.js (`?`, menu, filter + user for the hint), guide.scss (hint, chip focus ring; the unused `.lrn-kbd` rule removed), models/learn_guide.py (`_place_keys`), content (2 words), tests (guide_truth.py, test_plainwords_p1b.py new, field_help.test.mjs, test_plainwords_p1.py, test_payaicalm_p2.py, `__init__`) |
| pb_payruns, pb_payrun_wizard, pb_people, pb_approval_config, pb_time_hub, pb_import, pb_records, pb_pay, pb_statutory, pb_govt_reports, pb_formula_studio | `learn_manifest.py` only (plain data; pb_pay also one Vietnamese sentence) |
| pb_clock, pb_dashboard, pb_payslip_review | unchanged — their fields were already found |
| docs | data.js (2 words), ledger W4 updated, W13–W20 |

Suggested tier: **normal** — JS / SCSS / static content, one Python method in an AbstractModel, manifests (data
read at registry load: copy the files and restart; `-u pb_learn` for the assets). `pb_learn/i18n/vi_VN.po`
unchanged (md5 60b5c8a5…).

## 9. Commits (no push)

| Commit | What |
|---|---|
| `abaf38be0` | Finder (labels, targets, `info`, every place, speed, placement), `?` back to PayAI, the hint, words, gate (S1 + S3) |
| `957464b53` | Tests (node T10–T12, test_plainwords_p1b, the changed old checks, test_09) |
| `4e71e7cb7` | field_info.js header comment |
| `6326bfca6` | Pay runs, Run payroll (+ S4a), People manifests |
| `153ca69c9` | Approvals, matrix, Time manifests |
| `fc862bb7a` | Import, Records, Pay review manifests (+ the Vietnamese budget sentence) |
| `e8706764d` | Statutory, filings, formula studio manifests |
| `f78100b7e` | Ledger W4, W13–W20 |
| (this report) | P1b report |

S1 and S3 share one commit: both live in field_info.js and coach.js and interactive staging is not available
(as in P1).

## 10. Clean-up

Checked after: clone database dropped (0 `pwords%` databases), its file folder gone, `/tmp/pwb` (confs,
stage tars, logs, the walk logins file) removed, 0 `pwb*` units, ports 8441–8446 closed, the only `odoo-bin`
on the box is the live service, local tunnel stopped (port 8443 free), browser pages closed, the local copy of
the walk logins deleted, no snapshot files left in the main repository. The walk logins lived only in the
dropped clone. Nothing live was touched (no deploy, no restart, no write to a served database).

## 11. Open items / for Fable

1. **Run payroll › "What should these values do?"** is not drawn where `pb_payroll_templates` is installed
   (it is on payobook; it comes with `pb_updates`): the add-on replaces the question with "Compute now. Choose
   what to keep afterwards." and asks later, in Input changes, with the words "Keep selected for future
   payrolls" / "This payroll only". The field's text still names "Update Payobook" / "This run only". Owner
   question: point the help at that note with words to match, or drop the field where the add-on is on.
2. Coverage (Run payroll) and the three Pay runs warnings could only be checked with their real markup placed
   on the page: this database has no scheme that reads a spreadsheet and no run in those states.
3. Import: a batch row in state "Matched" also gets the Matched column's help on its status badge (same word;
   the first field to find an element keeps it).
4. The (i) in the two disabled People tiles reads "disabled" to a screen reader (it inherits the tile).
5. On a phone, fields marked on a button (Time tabs, Records buttons, lane titles, Source order, Storage,
   Time-clock punches, Contract, Undo) are explained through PayAI's Fields list, not by a tap.
6. Product-module test suites not run on the clone (see 2b).
