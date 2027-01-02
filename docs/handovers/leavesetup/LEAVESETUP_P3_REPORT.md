# LEAVESETUP P3 — report (Opus, 12 Dec 2026)

Branch `leavesetup` (worktree `gitlocal-worktrees/leavesetup`) on `origin/19.1` at `5c745edcb` (P2 + the P3 handover).
**Not pushed, not released, no PENDING row, nothing restarted on the live server.** Close-out: `LEAVESETUP_CLOSEOUT.md`.

| Commit | What |
|---|---|
| `d1d3a2ff9` | pb_leave_setup + pb_timeoff: steps 3–5 (moved kinds list, holiday cards, new checks, finished state), A4 polish, C1 confirm, C2 new companies on paths, C4 banner line, vi/id, lesson anchors, tests 1–7, 11, 12 |
| `488fe724f` | pb_settings: the leave step is Leave set-up (builder, soft lookup), old list deleted, step words, "is set up" card links + layout, tests 8, 9 |
| `64a6ca8f2` | Learn (§D, built by a sub-agent from my brief): two walkthroughs, three answers, anchors, test 10 |
| `413d5fafa` | found on the clone walk: walkthroughs open Leave set-up on step 1 |
| `193a012d2` | found by the baseline comparison: older suites keep their companies on their own routes; pins follow the moved list |
| `7e810d42f` | found on the clone walk: the way back lands on the step it left; step 3 columns fit a phone |
| (this commit) | report, close-out, ledger LS-G22…G29, unused P2 step styles removed |

Versions to release: **pb_leave_setup 19.0.1.6.0, pb_settings 19.0.1.20.4, pb_timeoff 19.0.1.24.1, pb_learn 19.0.20.13.44,
pb_approval_config 19.0.1.16.1** (tests only). No migration in P3.

## 1. Tests 1–12

| # | Test | Where | Result |
|---|---|---|---|
| 1 | moved list: days / pay / who pays / Undo through `save_kind`; policy row refused with "How this kind is paid is set by your leave policy." | `pb_leave_setup/tests/test_leavesetup_p3.py::test_01` | pass |
| 2 | `allowance` warn → done; `holidays` warn for SG with people and no holiday → done after one | `::test_02` | pass |
| 3 | `holidays:SG`, `reach:<kind>` (look), empty payroll team with `people: payroll_mgr` → `get_people_action` on that team; no door for a reader who may not open People & backups | `::test_03` | pass |
| 4 | `finished` only with no fix check; `summary` counts; every rail step done | `::test_04` | pass |
| 5 | C1 both directions: confirm names the other companies, nothing written; `confirmed=True` writes and mirrors; P2 refusal for someone not in every company; company-only kind never asks (+ `test_05b` the drawer saves the rest and waits) | `::test_05`, `::test_05b` | pass |
| 6 | C2: new company has 4 ready-made paths, one main row per visible kind, adopted (3 `lp:` bindings); a failing switch still creates the company, logged | `::test_06` | pass |
| 7 | C4: `legacy.lines[0]` = `adoption_preview().today[0]` un-adopted, `[]` adopted | `::test_07` | pass |
| 8 | pb_settings static: builder steps for `leave_set_up`, no `LISTS.leave`/`leaveRow`/`pb.leave.setup`, new words, no `@pb_leave_setup` import, manifest unchanged | `pb_settings/tests/test_leavesetup_p3.py::test_08` | pass |
| 9 | done-card `jump` (no hoot precedent in pb_settings: static + browser) | `::test_09` + walk §4 | pass |
| 10 | lessons: catalogue, anchors exist, no retired place named | `pb_learn/tests/test_leavesetup_lessons.py` (9 tests) | pass |
| 11 | vi_VN / id_ID / .pot complete for P1–P3 words (P2 reader + the new file); pb_settings vi + pot | `test_leavesetup_p3.py::test_11` | pass |
| 12 | no Odoo / workflow / binding / route / adopt / engine in a P3 word; no literal string prop on GsDone / GsListEditor | `::test_12` | pass |

## 2. Baseline BY NAME (H1)

Before = `5c745edcb` as a full detached worktree; after = final code. Both on copies of `ls_p3_lvl` (sf_t2_base + `-u all`
with the P2 code), `-u` and `--test-tags` the six modules.

| module | before | after |
|---|---|---|
| pb_approval_config | 198 | 198 |
| pb_timeoff | 263 | 263 |
| pb_leave_setup | 125 | 135 |
| pb_me_team | 19 | 19 |
| pb_settings | 205 | 207 |
| pb_learn | 455 | 464 |
| **total** | **1265** (31 failed + 12 errors, 42 names) | **1286** |

The first after-run had five new names (`TestManagedRoutes.test_04/06/17` — the Matrix fixture company was now adopted at
creation, C2; `TestInPlaceStatic.test_t10`, `TestP8cStatic.test_t8` — pins of the moved list); fixed in `193a012d2`
(`pb_approval_config` + `pb_settings` re-run: no name outside the baseline). The final full run had one new name,
`TestLeavesetupLessons.test_05` (it pinned the old lesson address changed in `413d5fafa`); fixed in `7e810d42f` and
re-run with P2, P3 and lesson classes: **0 failed of 38**. After those fixes the failing names are exactly the 42 baseline
names (`comm` empty both ways for the modules re-run).

## 3. Upgrade (H2) and clone (H3)

**H2** — copy of the P2-level base, `-u pb_leave_setup,pb_settings,pb_timeoff,pb_learn` only: exit 0, **0 ERROR /
CRITICAL**, versions as above.

**H3** — `ops/claude_clone.sh up` twice (at `64a6ca8f2`, then at `193a012d2` with pb_approval_config): each
upgrade **0 ERROR / CRITICAL**, versions as above. The P2 release (09:17 UTC) was DONE before the first `up`; START/DONE
and NOTE lines (DEMO walk users, a DEMO department/division, one DEMO holiday, the company "DEMO LS P3 Walk Co") are in
`/opt/deploy-notes.md`. **Dropped at 11:09 UTC** (service inactive, database gone, `/tmp/claude-clone` removed).
C2 on real copied data: the company created on the clone had 4 ready-made paths, 73 main rows = 73 visible kinds, 3
active `lp:` bindings, adopted. Live read-only check of adoption today is in the close-out §2.

## 4. Browser walk

Headless Chrome over CDP (LS-G18), DEMO walk administrator (Time off administrator, HR manager, approvals admin; on the
clone also company and payroll rights for the C2 check). **Console clean** on every page of the clone walk (the only
messages are the headless shell's "Worker service failed to initialize" warnings).

Verified on the clone by script-driven clicks (element `.click()` / `change` events in the page, not a human mouse):
- **Settings › Workforce, First time** (1440 and 390): "Workforce is set up" card top-aligned beside THIS AREA (card
  140–340 px, side card 140–266 px at 1440); its link "Leave set-up" **opens the step** (Leave set-up in place, its own
  five-step rail, **no second top bar**, First time footer "Next: check and finish"); the inner Continue moves Leave set-up
  to step 2; the rail's Check and finish brings the card back. Later on → the leave step shows Leave set-up in place.
  Before/after (Workforce, People, Payroll; 1440 and 390, local, baseline code vs P3 code): before, the link changed
  nothing in all three; after, it opens the step in all three; before, Payroll's and Workforce's card hid THIS AREA (wide
  builder layout). Shots: `…/scratchpad/p3/walk/b2-{before,after}-{1440,390}/`.
- **All five steps to the finished state** (1440): six pay answers decided in step 3 (rail "6 with pay to decide" →
  "Set on each kind", toast "… saved · Undo"); step 4 United States card; after one holiday, step 5 shows **"Leave is set up
  · 6 kinds of leave on · 4 approval paths in use · holidays for 1 country"**, ring full (`100 100`); "See a request the
  way an employee does" brings Try an example into view with focus in it.
- **Holidays door**: "Change holidays" → Workforce › Time off › Holiday calendar, United States picked, "Back to Leave
  set-up" chip. Back returned to step 1 on the clone (P2 gap, LS-G28); fixed in `7e810d42f` and verified locally only
  (Back lands on "Which days is everyone off?").
- **Checks triggered and cleared**: "5 kinds of leave have no pay answer yet" and "United States has people but no
  holidays in 2026" both present, both gone after the fixes; the finished state followed.
- **C1**: shared "Compensatory Days" moved onto "No approval" → dialog "Change it for DEMO LS P3 Walk Co too? This kind
  is shared with 1 other company. It changes for them too." → yes → both companies on No approval; moved back to
  "Manager only" → the same question → yes → the other company on "HR only" (P1's mirror), kind says `manager`.
- **C2**: company created on the clone through the ORM (`res.company.create`, as superuser in the clone's shell — the walk
  user's freshly granted contact-creation right was not picked up by the running service), on approval paths at once.
- **Lessons**: both walkthroughs played to "End of the walkthrough" (service `learn.scenario`, watch mode, Next pressed
  per scene). Every scene's anchor found, except scene 7 of "Set up leave" whose Continue is pressed and then replaced by
  Finish (step 5), so its spotlight goes after the press (LS-G29); the page did reach step 5.
- **390 px** (clone): all five steps, page never wider than the screen; on step 1 the path picker sits under the kind's
  name (column hidden); step 3's list scrolls sideways inside its card.

Not verified by the walk: own-path editing beyond what the lessons open (unchanged since P2); the step-3 column widths and
the Back-to-step fix were checked locally, not on the clone (last commit came after the drop).

**Visual differences from the mock-up left in** (P2 report §4 items still stand):
1. Step 3: an editable list (Kind · Days a year · Is it paid? · Who pays) with "Still to decide (N)" first, then "Leave
   policies in use" (name, country · people, Open; header button "Leave policies"); the mock's three number cards and the
   per-country "Start one" rows are not built. Heading "How many days, and is it paid?" (handover; mock "what is paid?").
2. Step 4: one card per country (calendar, "N holidays in 2026" chip or amber "No holidays in 2026 yet.", next three,
   "Change holidays"); mock had one row per country with Open.
3. Step 5: checks are one line + "Needs fixing"/"For your information" (mock: a second explanatory line); the finished
   state is the shell's done card with the counts line (mock: "Leave is set up, and nothing clashes").
4. "Where this shows": three lines (the leave request form, the manager's approvals, the Approvals page) as the handover
   asks; mock had four chips including Payslips.
5. Inside Settings the step shows two questions (Settings' "How is leave set up?" and the page's own step question), as
   the Workforce set-up step does.
6. The "is set up" card keeps the shell's centred done card (compact padding), beside THIS AREA.

## 5. Deviations (each with why)

1. **"Nobody can ask for it" check** (A3): no such set-up check exists in `leave_setup.py`; it is worked out from the kind's
   country (`_type_country`) against the countries of work people have here (`pb_leave_country_id`, the same rule the
   request form offers kinds by). Level `look`, door to step 1; silent when nobody has a country.
2. **Holidays door**: TIMEOFF2 P4 has no per-country context key (the country is the Time off line's remembered choice).
   The door opens Mission Control's Time off lens with `pb_cmd: "tab_holidays:<code>"`; pb_timeoff learned that verb
   (picks the country if it has people, opens the tab). Fallback: the plain Public holidays screen.
3. **Step 4 data is in `get_set_up`** (`holidays`); `get_holidays()` is gone — the rail status and the check need it anyway.
4. **Extra fix check "No kind of leave is switched on."** so that finished ⇔ every step done (the ring is full only then).
5. **C1 details**: onto "No approval" checks LS5 (works in every company) before the parts-of-the-business check, which
   now also covers the other companies' exceptions; the drawer saves everything else and returns `confirm` +
   `confirm_path_id` (the screen asks, then `set_kind_path(confirmed=True)`); `delete_path` moving a shared kind that would
   need the question refuses with the LS5 sentence. The board, the kinds row picker and the drawer all ask.
6. **C2 key `pb_lp_keep_legacy`** (context, documented on `create`) so suites whose story is a company on its own route
   keep it: P1/P2 fixture `LeaveSetupCase`, P2 test 13, `MatrixCase` (pb_approval_config tests; manifest bumped).
7. **`keys: "own"`** on the two leave builder steps (the Workforce set-up precedent): Alt+arrows / Ctrl+Enter belong to the
   page while it is shown; pb_settings' P8c pin counts 6.
8. **"is set up" card**: a `doneSeen` flag (not `setMode('later')`), so First time's footer (Back / Next) is there after a
   link; Check and finish shows the card again. `wideStep`/`builderStep` are off while the card shows (LS-G26).
9. **Inside Settings** the Finish button of step 5 is hidden and the done card's button is "See a request the way an
   employee does" (Back to Settings would leave Settings for Settings).
10. **pb_settings has no Indonesian catalogue** (LS-G24): its two new lines are in vi + pot only.
11. **Nine P2 words had python-only entries** (never sent to the browser, so English in vi/id): flagged `odoo-javascript`
    (LS-G23).
12. **Lessons**: watch-only walkthroughs on the real page (Leave set-up has no practice copy), EN + VI (the catalogue has no
    Indonesian); their screen opens `action_pb_leave_kinds` (always step 1).
13. **Embedded Kinds of leave table** keeps a 880 px minimum and scrolls inside its card (it squeezed headings to one letter
    per line in Settings' narrow middle).
14. Kept from P2: the kind drawer's path picker is still labelled "Who approves it".

## 6. Self-review and simplify (H4)

Section by section: A1–A4, B1, B2, C1–C4, D, E, F built; each test above maps to its section. Simplify: no third copy of
the kinds list (moved; pb_settings has none, pinned by test 8); the page reuses `GsListEditor`, `GsDone`, the board's
`refusal`; one `setKindPath`/`sharedAsk` helper serves the board, the kinds list and the drawer; removed the P2 step-3/4/5
styles and getters the new steps replaced (`get_holidays`, `loadHolidays`, `payOpenWords`, `.pblsu-sum*`, `.pblsu-allgood`);
the one-off state push for Holidays was replaced by the page's exported state. Public repo: no credential, customer name
or customer data in code, tests or docs (tenants are "tenant A/B" in the close-out; the walk password stays in the
scratchpad); fixtures DEMO-prefixed. No user-visible "Odoo".

## 7. New gotchas

`LEAVESETUP_LEDGER.md` LS-G22 … LS-G29.
