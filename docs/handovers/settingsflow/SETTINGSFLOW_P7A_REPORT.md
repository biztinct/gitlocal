# SETTINGSFLOW P7a — report ("everything in place", part 2a: the twelve plain lists)

Built from `SETTINGSFLOW_P7_HANDOVER.md` §0–§2 (P7a only; §3 P7b not started) in worktree
`gitlocal-worktrees/settingsflow` (branch `settingsflow`). Ledger: `SETTINGSFLOW_LEDGER.md` (new gotchas SF53–SF58).

## 1. Commits on `19.1`

| Commit | What |
|---|---|
| `96928323b` | handover, inventory, pending row (architect) |
| `55f79163b` | SETTINGSFLOW P7a: everything in place, part 2a — twelve plain lists edited as rows (+ ledger SF53–SF58) |
| `59b8f1820` | deployment log: P7a ready for release (carries the Pay Review help) — **released** (module trees = `55f79163b` + Codex's pending `pb_pay` / `pb_learn` already on 19.1) |
| this commit | this report, deployment log (released), programme state |

`origin/19.1` did not move during the build; pushed fast-forward, nothing rewritten.

## 2. Tests (local, `~/odoo19`, copies of `sf_p7a_base` = `sf_p6_base` + `pb_expense_allowance` + P6 code)

Same command both sides: `-u pb_settings,pb_guided_studio,pb_pay --test-enable --test-tags /pb_settings,/pb_guided_studio,/pb_pay`.
Before = `96928323b`'s three modules (`git archive`) in a folder ahead of the worktree; after = this branch's three
modules copied the same way.

| Suite (odoo.tests.stats) | Before | After |
|---|---|---|
| pb_settings | 212 | **231** (`test_settings_lists`, 9 tests + T10 count) |
| pb_guided_studio | 12 | **13** (test_32) |
| pb_pay | 152 | **157** (`test_settings_bands`, 3 tests) |
| **result line** | 288 run — 4 failed, 3 errors | 303 run — 4 failed, 3 errors, **the same 7 names** (diffed) |

**Failing-name diff: none new, none gone.** The 7 baseline names: pb_guided_studio `test_22` (walks a sibling folder),
pb_settings `TestSettingsHomes.test_t1`, `TestStepWords.test_t4` (sibling folders — frozen-folder artefacts, as in P6),
pb_pay `test_t11_every_icon…`, `test_the_look_invents_no_colour…` (frozen-folder artefacts), `TestT3bLetterToken.test_t3b_9`
and `TestVietnameseIsComplete.test_t4c` (46 of 946 exported pb_pay words still English — pre-existing, Codex's
PLAINWORDS area). Run again in the real layout (worktree only): **401 tests, 2 failed** — `test_t3b_9` and `test_t4c`,
both on the before side too; every pb_settings / pb_guided_studio test passes.

One earlier test amended (listed, not hidden): `TestInPlaceStatic.test_t10` — the INPLACE count 8 → 21.

| # | Test | Where | Result |
|---|---|---|---|
| T1 | ten models, table-driven: a writer writes the field the list edits; a reader without the right gets `has_access('write') = False` (what the page asks) and an AccessError on write. Companies through `company_list_save` (name / country only, empty name and other fields refused, plain user refused by the access list). Static: each `LISTS` adapter names exactly its own model; the one generic writer writes `cfg.model` only; no `sudo`, no `unlink` in the client. Pay bands: `band_list` for a manager (`can_write`), a viewer (read-only, every save refused), a plain user (`allowed: False`, no rows) | `test_settings_lists` T1/T1b/T1c, `pb_pay/test_settings_bands` | pass |
| T2 | archive needs the confirm: Pay bands `set_band_active(…, False)` refused unless `confirmed is True` (False, None, "yes", 1 refused); the record stays, Undo (bring back) needs no confirm. Every "On" column asks before switching off (`ON_COLUMN` → `OFF_ASK`); switching is `action_archive` / `action_unarchive`; nothing deletes | `test_settings_lists` T2/T2b, `test_settings_bands` | pass |
| T3 | two companies: `'|'` model (`pb.hiring.criterion`: shared + own shown, the other company's never) and `in` model (`pb.expense.allowance`: only own). Per-diem policies have no record rule: the page narrows itself (`company_id` False or the reader's companies) — asserted in code and on data. Pay bands narrow to `company_ids` empty or the reader's companies. New lines belong to the reader's company | `test_settings_lists` T3*, `test_settings_bands` | pass |
| T7 | shell byte-identical: before code (port 8070) vs this branch (8069) on the same database copy — outerHTML of Add employee **9,721** chars, Leave policies **18,302**, Workforce setup **29,298** — identical hashes. Plus `test_31` (additive) and the new `test_32` | W9-style walk, pb_guided_studio | pass |
| T8 | no "Odoo" in any new string; every `_t` of `settings_inplace.js` in `pb_settings.pot` AND `vi_VN.po` (T10); new shell word in pb_guided_studio `.pot`, `vi_VN.po` and `id_ID.po` (test_26); new pb_pay words in `.pot` + `vi_VN.po`. `PoFileReader` parse clean on all seven files (pb_settings 920 rows, pb_guided_studio 37, pb_pay 1,326) | T10, test_26, parse script | pass |

## 3. What is changed in place now (EN words; VI in `vi_VN.po`)

Every list: one `INPLACE` line + one `LISTS` adapter in `pb_settings/static/src/js/settings_inplace.js` (P6 §8 recipe).
Pay bands use the Pay Bands screen's own server half; Companies a small `pb.settings` save (SF53); the other ten go
through `ormList` — the ORM under the reader's own rights (`has_access` on the empty model for read-only rows; access
lists and record rules do the checking; no sudo anywhere). All get the wide middle (`kind: "list"`, SF49).

### Columns — mapped / dropped

| List (step) | Columns shown | Add | Archive / remove | Notes |
|---|---|---|---|---|
| Home › Who looks after them (`pb.hr.comm.default`) | Company (static, always), Who looks after them (pick: logins of that company), Why (text, may be empty) | type a person's name (exact, else the only match) → a row for the reader's company; "No one with a login is called …" otherwise; a second row for a company is refused by the model | **none** — the model has no `active` (handover: refuse removal) | empty state says the HR lead looks after them |
| People › Pay bands (`pb.pay.band` via `pb.pay.bands`) | Job family (pick), Level, Country (pick), Lowest, Middle, Highest, From (date), People (static) | **none in place** (see deviations) | archive (asked first) + Undo, through the bands approval route | **Until dropped** (more options; see §4) and Currency not shown |
| Hiring › What a panel scores on (`pb.hiring.criterion`) | What is scored, What a five looks like (may be empty), On | name → line for the reader's company | On = archive (asks first) | |
| Hiring › What a background check covers (`pb.hiring.bgv.template`) | What is checked, What good looks like, Must be answered (switch), On | same | same | |
| Hiring › What a joiner is asked for (`pb.hiring.doc.template`) | What is asked for, What we need exactly, Must be sent (switch), On | same | same | |
| Expenses › Per-diem policies (`pb.trip.policy`) | Policy, Country (pick + "Any country"), City (pick + "Any city"), A day, Currency (pick), Paid with (pick), On | name → **switched off**, reader's company ("Set the rate, then switch it on") | On = archive | the model's "Per-Diem Channel" mapped to "Paid with" |
| Expenses › Trip expense categories (`pb.trip.expense.category`) | Category, Order (number — the block has no drag), On | name | On = archive (the model has `active`) | the expense product mapping stays under More options |
| Expenses › Yearly claim limits (`pb.expense.allowance`) | Year, Kind of expense (pick), For (static: "Everybody" or the person), Limit, Currency (static), Why this figure, On | kind of expense → this year, everybody, **switched off**; a twin for the same year is refused | On = archive | a limit for ONE person is added under More options |
| Talent › Goal years (`pb.goal.cycle`) | Goal year, Runs from / Runs to / Half-way (dates), Days to write, **Status (Being set up ↔ Open)** | name → 1 January–31 December of the first year in it (else this year) | none (handover: add only) | Status: see deviation 3; Closed is read-only words |
| Talent › Question library (`pb.voice.library`) | Question, Answered as (pick), Theme (pick), Options ("Yes; No; Not sure" ↔ one per line; only for "Pick one option"), On | question → reader's company | On = archive | |
| Main › Group — Exchange rates (`res.currency.rate`) | Date, Currency (static), "Value in VND" (= the company's money for one unit; `inverse_company_rate`), newest first, pages of 50 | currency code → today, copied from its last rate; own money and a second rate the same day are refused | none (handover: add only) | "Open Your group" stays an Open button (P8 builder) |
| Main › Companies & Tenants — Companies (`res.company`) | Company, Country (pick), Currency (static) | none | none | platform only (unchanged gate); "Open Tenants" stays (P8); company creation stays under More options |

Every change: "Saved" by the cell, toast "<step> changed" with **Undo** (then "Changed back"); a refused change puts the
cell back and shows the plain message under it. A pay band change held by the approval route shows "Sent for approval —
<who>" and leaves the row as it was (no Undo: nothing changed yet). Adds that start switched off say so.

## 4. Behind "More options", and why

Every converted step keeps the quiet "More options" link to its full screen for the rare extras: adding a pay band and
its end date ("Until") — a band cannot exist without a family, a level and three amounts above zero, and its end is set
when its successor is written (the Pay Bands screen has the form, suggestions and import); a claim limit for one person;
a per-diem policy's sequence and company; the trip category's expense product; closing a goal year (it freezes the year
and stamps scores — `close_cycle` refuses while anything is unscored); removing "Who looks after them" (no `active` on
the model, so no archive exists); deleting an exchange rate; creating a company.

## 5. Walks

Local `sf_p7a_walk` (= `sf_p7a_base` + this branch), walk user with a run-time password (scratch file, never in the
repo; deleted at the end), headless shell over CDP (SF28). Server copy: `claude_clone` (p0clone).

| # | Local | Server copy |
|---|---|---|
| W1 | Home, People, Hiring, Expenses, Talent and main Settings: every converted step draws its list in the middle; the only buttons left are "More options", plus "Open Your group" on Group (Tenants is not installed locally) | same on the p0clone copy (Pay bands: empty state "No pay bands yet…"; Talent also shows Review forms) |
| W2 | Who looks after them: unknown name refused, add, note + Undo, rail "Companies with a named person: 1". Pay bands: Highest +1,000 → "Sent for approval — Platform support (recovery account)", row unchanged; archive asks (Cancel keeps it; Archive → held the same way). Hiring: add, help text set then cleared (optional cell), empty name refused, switch off asks → is-off row → Undo; Must be answered toggled + Undo. Per-diem: add (off), rate, city, switch on. Trip categories: order + Undo. Claim limits: "Travel" (two matches) refused, "Meals" added (off), limit, on, a twin refused. Goal years: add, end before start refused with the model's message, days + Undo. Question library: add, kind → choice, options "Yes; No ;  Not sure" → "Yes; No; Not sure". Group: own money refused, USD added, 25400 + Undo, 0 refused. Companies: rename + Undo, no page reload (SF53) | all pass on the copy; its company money is USD, so VND was the added rate; a second rate the same day: "Only one currency rate per day allowed!" |
| W4 | live flags removed (through the ORM, SF31/SF36), goal years archived: Talent opens in First time, Goal years "Needed first", 0 of 1; add "2029" → still needed (rule = an OPEN year); Status → Open asks ("Open 2029? People can be given their goal sheets for it…") → "Done", 1 of 1. Hiring / People in First time: lists render under "Ready with defaults"; Expenses and Home have no needed step (Later on). Flags and years put back | — |
| W5 | 1440 / 1280 / 700 px on nine lists: no sideways scroll of the page, the root or the stage; at 1440 every list fits its card (after dropping Until and narrowing Per-diem); at 1280 Pay bands, at 700 most lists scroll sideways INSIDE their card (the block's contract); worst label 4.76:1 (muted header on white), inputs 17.26:1; focus ring on cells | — |
| W6 | Vietnamese: headers "NỘI DUNG KIỂM TRA · THẾ NÀO LÀ ĐẠT · BẮT BUỘC TRẢ LỜI · BẬT", "CHÍNH SÁCH · QUỐC GIA · THÀNH PHỐ · MỖI NGÀY · TIỀN TỆ · TRẢ QUA · BẬT", "NGÀY · TIỀN TỆ · GIÁ TRỊ THEO VND"; add rows "Thêm chính sách, ví dụ \"Hà Nội\""; "Thêm tùy chọn", "Mở Tập đoàn của bạn" | — |
| W7 | 0 errors from Settings code. One warning on the Home hub, `pb_home_hub: could not read the period state` — the hub's own payroll tracker refused for a walk user with no payroll role (environment, same family as SF19/SF35; not Settings code) | same warning only |

Screenshots were looked at and deleted.

## 6. Server test copy

`ops/claude_clone.sh up pb_settings,pb_guided_studio,pb_pay` (WHO "Opus SETTINGSFLOW P7a clone"): 15:31–15:34 UTC,
p0clone → `claude_clone`, 3 modules upgraded in 1 min 54 s, 0 ERROR / CRITICAL, `127.0.0.1:8099` answered 200; the walk
user's password and roles set on the copy only (odoo shell, password through stdin, never on disk); W1 + W2 walked
through an ssh tunnel; `drop` 15:42 UTC: service inactive, database gone, `/tmp/claude-clone` gone. Every START has its
DONE (SF52). `odoo-server`, nginx and PostgreSQL were not touched.

## 7. Release

Deploy notes read first: no START open (the clone's START/DONE pairs closed), last release Opus P6 14:10 UTC; nothing
of mine had gone live inside another release (SF11). `pb_pay` on 19.1 already held Codex's ready, clone-checked
"Pay Review help" (f05a693c2, 9bba8b087; pending row "Awaiting live release"), so `pb_learn` was released with it
(deviation 9). Line written by the script:

`2026-12-07 15:43 UTC | Opus SETTINGSFLOW P7a | START … 15:52 UTC | DONE | pb_settings,pb_guided_studio,pb_pay,pb_learn | payobook,payobook_template,p0clone,rize,sudima | 524s down, 542s total | tier=normal commit=59b8f1820 backup=nightly` — **RESULT: OK** (8 December 2026, 2:43–2:52 am Sydney).

**Versions** (installed = manifest on all five databases): pb_settings 19.0.1.16.0 · pb_guided_studio 19.0.1.8.0 ·
pb_pay 19.0.3.10.0 · pb_learn 19.0.20.13.29. Every upgrade EXIT=0 errors=0; backups = last night's nightly (20 h old,
OK); scheduled jobs restored (same counts before and after); all five warmed 200.

**Content**: the four module trees on the server hash byte-identical to `59b8f1820` (skipping `__pycache__`, `*.pyc`,
`.DS_Store`). **Server log** since 15:43 UTC: only sudima's "Attendance policies: calculate published shifts" job
interrupted at 15:43:07 by the release's own stop ("cursor already closed", 5 lines); nothing since the restart.

**Live look on payobook.com** (QA login, password read at run time and never written; only rail steps and tiles
clicked — no cell, switch, button or add row touched): Home › Who looks after them, People › Pay bands (empty state —
no database has a pay band yet), the three Hiring lists, the three Expenses lists, Talent › Goal years (read-only for
the QA login: no goals role — Status shows as words) and Question library, main › Group (exchange rates, "Open Your
group" kept). Console: 0 errors.

## 8. Deviations

1. **Two small additions to the shared list block** (handover: "config only, no new block code"): `optional: true`
   (a note / help line could never be cleared — P6's text cell refused empty) and `type: "date"` (the browser's date
   picker instead of typing "2026-12-31"). Additive; columns without them behave as in P6; Add employee / Leave
   policies / Workforce setup byte-identical (T7). pb_guided_studio 19.0.1.8.0.
2. **Pay bands: no add in place, no "Until" column.** A band needs a job family, a level and three amounts above zero
   before it can exist (model constraints), and the list's add row takes one word; its end date is set when the next band
   is written. Both stay under More options (the Pay Bands screen has the band form, suggestions and import). Every pay
   band change goes through the Pay Bands approval route (SF55) — locally it was always held.
3. **Goal years: Status is a choice (Being set up ↔ Open)**, not static words. Talent's needed-first rule is "an open
   goal year", so a static status made the First time step impossible to finish in place. Opening asks first and uses
   the goal year's own `action_open` (one open year per company — the model refuses a second and names it); moving back
   uses `action_back_to_draft` (also asked). Closing stays under More options.
4. **"On" is the archive** for the hiring lines, per-diem policies, trip categories, claim limits and questions (as P6
   did for Kinds of leave): switched-off rows stay listed (greyed) so they can be switched back; switching off asks first.
   Only Pay bands has an archive button (rows leave the list; Undo brings them back).
5. **New per-diem policies and claim limits start switched off** (a rate or a limit of nothing would change what
   people are paid or block claims the moment they are added).
6. **Companies are saved through `pb.settings.company_list_save`**, not the ORM: the web client reloads the whole page
   after any `res.company` write it sees (SF53).
7. **Who looks after them: no removal in place** (the model has no `active`); Company is always static (one row per
   company is the model's rule; a new row is for the reader's current company).
8. **"People" column in Vietnamese reads "Con người"** (the existing shared word, also the menu's name); P6's Job
   structure list has the same.
9. **The release carries Codex's pending "Pay Review help"**: P7a changes `pb_pay`, whose 19.1 copy already held
   Codex's clone-checked, ready help cards (f05a693c2, 9bba8b087); shipping half of it would leave the lesson behind, so
   `pb_learn` went in the same release. Both rows moved together in the deployment log.

## 9. New gotchas (ledger)

SF53 res.company writes reload the page; SF54 eager `vals` object literals; SF55 pay band changes held by the approval
route; SF56 the block's optional / date cells; SF57 a full `.pot` export re-wraps long msgids (append instead) and the
shell's id_ID catalogue; SF58 `has_access` over RPC takes ids first.

## 10. For P7b

- The list block now has `optional` and `date` cells; P7b's nested Journey steps (days after, escalate after) can use
  number cells; dates are there if needed.
- `ormList(cfg)` (settings_inplace.js) is the generic ORM list: `model, fields, order, row, vals, columns`, optional
  `domain, context, prepare, create, onOff, save` (a server half instead of the ORM write). Write `vals` as one function
  per key (SF54). Selections: `choices(self, model, field)` reads the model's own translated labels.
- A held change: an adapter's `save` / `remove` / `restore` may return `{held: "<words>"}` — the page shows it as a
  toast and leaves the row (used by Pay bands; the same path suits any approval-routed screen).
- A step whose list is one of several cards: `card: "<card id>"` in INPLACE keeps the other cards as Open buttons
  (`keptCards` / `moreCards` in settings_studio) — P8's embedded builders can reuse it.
- The row panel (`GsRowPanel`) does not exist yet; P7b builds it.
- Local databases kept: `sf_p7a_base` (P6 code + pb_expense_allowance) and `sf_p7a_walk` (this branch, walk data);
  the test copies were dropped.
