# SETTINGSFLOW P5 — Learn catch-up (handover)

Architect: Fable, 2026-12-07. Builder: Opus (same session). Read first, in this order:
`SETTINGSFLOW_PROGRAM.md`, `SETTINGSFLOW_LEDGER.md` (rulings SF-R1…R16, gotchas SF1–SF37, **especially SF8, SF11,
SF12, SF17, SF31**), `SETTINGSFLOW_P4_REPORT.md` §11. The P2–P4 handovers describe the real screen you are copying.

Worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/settingsflow`, branch `settingsflow`, currently equal to
`origin/19.1` at `c56617198` (fetch first; Codex will have moved it).

## 0. Standing rules (binding)

- **White-label:** the word "Odoo" never appears in any user-visible string (lesson text, replica text, helper
  answers, PayAI wording, `.po` msgstr). Use "Payobook" or a neutral term. Technical identifiers stay as they are.
- Public repo: stage only your files; no `RIZE/`, `outputs/`, customer data, passwords.
- Never deploy to `abm`. Release only with `tools/release.sh` after reading `/opt/deploy-notes.md` on
  `Payobook19v2`; the commit must be on `origin/19.1`; never force-push `19.1`.
- No change to live data in this phase. Read-only checks on live sites only.

## 1. Goal

New clients now land in Settings in **First time** mode (P4), but Learn and PayAI still describe the P1/P2 page.
This phase makes the three things that *describe* Settings tell the truth about the final screen:

1. **Learn's practice copy of Settings** (the replica screen `hub_settings`) is redrawn as the guided page.
2. **The Settings screen guide** (the `next` / `blurb` / `tabs` text) and **every lesson that walks Settings** name
   places that exist today.
3. **PayAI's Settings paragraph** knows First time, "This is right", Check and go live and the mode switch.

## 2. Non-goals

- No change to the real Settings screens (`pb_settings`, `pb_guided_studio`) except the optional, additive
  `publishPlace` field in §4.4.
- No replica for each menu's Settings page. At a glance tiles in the replica are drawn quiet (no click target)
  unless a replica for that place already exists.
- No new lessons beyond the one in §4.3; no re-recording of videos; no change to Learn's engine.
- No change to the two open owner questions (Insurance & Tax with no country pack; Set up Workforce done rule).
  Fable asks the owner separately.

## 3. Verified facts (do not re-derive)

| Fact | Where |
|---|---|
| Lesson + screen-guide text is GENERATED: edit `docs/tutorial_poc/author/data.js`, run `python3 docs/tutorial_poc/author/tools/gen_learn_data.py` then `--check`, commit `pb_learn/static/content/learn_content.json`, bump `pb_learn`. | SF8 |
| The Settings screen guide entry is `hub_settings` in data.js (L11546–11636): `tabs` (still lists retired `structures`, an `hr` group, `statutory` and `hiring`/`announcements`/`documents` as if they were main-Settings categories), `often`, `blurb`, `next`. | data.js |
| The replica screen is `hub_settings()` in `pb_learn/static/src/engine/screens.js` (L1726): a card grid per group. Its menu entry is `MENU` key `settings` in `pb_learn/static/src/engine/fixture.js` (≈L2398): `lenses` = seven groups with `cats`; `structures` (retired, SF-R10) and `statutory` (now Payroll › Settings) are still listed. | screens.js, fixture.js |
| Lessons that open the replica: `newscheme` (L12798), `changeroute` (L12867), `currency` (L12914), `delegate` (L13215) — each lists `hub_settings` in `screens`. 47 lines in data.js say "Settings ›". | data.js |
| PayAI's product facts: `pb_payroll_ai_insights/models/payroll_ai_engine.py` L191 (`ONBOARDING_SYSTEM_PROMPT`, the "- Settings —" bullet). | SF8 |
| Learn finds the real page through `publishPlace` in `pb_settings/static/src/js/settings_hub.js` L496–514: `lenses` = seven groups, `lens` = current step's group, `switchTo(key)` takes a group or category key. `library.js:50` and `coach/guide_panel.js:69` key on tag/xmlid only. Keep this contract. | SF12, SF17 |
| The real page today (P4): two modes, a switch **First time / Later on** at the top; First time rail = **Needed first**, **Ready with defaults** (folded, "Show N more" / "Fold away"), **Finish** (**Check and go live**); footer "Next: <step>"; a **This is right** button on steps the system cannot check; the meter "n of m needed done"; Go live asks "Go live now?" and ends on "<Company> is live". Later on = **At a glance** (counts "N working · N need attention · N menus", a ring tile per menu's own Settings) then the steps by group, with **Find a setting**. Main needed-first: Your company, Access & delegation, Formula Engine, Approval Matrix. Exact words: P4 report §W1–W2 and §10. | P4 report |
| Main Settings groups and steps today: the PayAI bullet at L191 lists them correctly (Company, Access, Payroll, Workflows, Connect, System). Insurance & Tax and Bank layouts are in Payroll › Settings; Hiring, Documents, Announcements are on their menus' Settings pages. | P1–P3 |
| Codex (PLAINWORDS) edits data.js English with `apply_english.py` and releases `pb_learn` / `pb_payroll_ai_insights` every 20–40 min. Rebase conflicts on `learn_content.json`: take upstream's, re-run the generator and `--check`, bump `pb_learn` above upstream's. A later Codex release may carry your commit live — then verify, don't re-release older files. | SF11 |
| Baseline-failing tests that judge exactly this work: `TestGuideTruth.test_02b_practice_copies_say_what_the_screens_say` (`pb_learn/tests/test_guide_truth.py:149`), `TestLearnrevP4.test_c1_practice_copies_say_what_the_screens_say` (`pb_learn/tests/test_learnrev_p4.py:226`). | P1/P2 reports |

## 4. What to build

### 4.1 The replica (`screens.js` `hub_settings`, `fixture.js` MENU `settings`)

Redraw as the guided page, using the replica's existing building blocks (do not invent a new style system; reuse the
classes other replicas use for a left rail, a middle step and a right note — look at how the Add employee / Leave
policies replicas are drawn, if present, and clone them):

- **Top:** title "Settings", the mode switch **First time | Later on** (two buttons, Later on pressed by default),
  and **Find a setting** (a drawn, quiet field).
- **Later on (default):** middle = **At a glance**: a counts line ("18 working · 1 needs attention · 10 menus" —
  practice numbers, keep them plausible for the practice company) and a ring tile per menu Settings page
  (Payroll, People, Hiring, Workforce, Home, Talent, Learning, Calendar…; quiet). Left rail = the seven groups with
  their steps. Steps that already have a replica keep their `navAttr(screen)` (Formula Engine → `formula`,
  Access & delegation → `access`, Group → `schemes`, Approval Matrix → `matrix` if that replica exists); others are
  `quietAttr("Settings › <group> › <step>")`.
- **First time:** pressing the switch in the replica shows the First time rail: **Needed first** (Your company,
  Access & delegation, Formula Engine, Approval Matrix, with "Needed first"/"Done" status), **Ready with defaults**
  folded with "Show 16 more" (or the real count for the practice set), **Finish → Check and go live**. The middle
  shows the current needed step with **This is right** and "Next: <step>"; Go live greyed with its reason. No real
  saving: the replica only draws.
- Remove `structures` and `statutory` from the main Settings `cats` (SF-R10, P1). If a lesson still needs the
  `statutory` replica, reach it from **Payroll › Setup/Settings** instead (the `pay` hub's settings lens) — make the
  replica's breadcrumb say "Payroll › Settings › Insurance & Tax".
- Keep `data-coach="rep-settings"` on the root (anchors / coach tests). Add anchors only through the registry
  (`pb_learn/static/src/anchors.json`) and reference every new one, or `TestAnchorRegistry` fails.
- Vietnamese for every new string, through `B(en, vi)` as the file already does.

### 4.2 Screen guide (`data.js` `hub_settings`)

- `tabs`: exactly the seven groups the real page publishes, plus the category keys the real page still accepts in
  `switchTo` that lessons use (SF12/SF17). Drop `hr`, `structures`, `statutory`, `hiring`, `announcements`,
  `documents` from main Settings **unless** a deep link still sends a key there — if so, make its text say where it
  lives now ("Insurance & Tax is in Payroll › Settings").
- `blurb` / `next`: say the page has two modes. Suggested English (Codex may re-word later, keep it short):
  `next`: "A new company starts in First time: answer the few steps marked Needed first, press This is right where
  nothing can be checked, then Check and go live. After that the page opens in Later on: start at At a glance, or
  type in Find a setting."
- `often`: keep; make sure each key still lands.

### 4.3 Lessons

- Re-check all 47 "Settings ›" place names in data.js against today's screens; fix each one that names a place that
  moved (e.g. "Settings › Payroll › Insurance & Tax" → "Payroll › Settings › Insurance & Tax", Salary Structures is
  retired). List every change in the report (old → new).
- The four lessons that open `hub_settings` (`newscheme`, `changeroute`, `currency`, `delegate`): walk each in the
  local Learn player after the redraw; each spotlight must land on something drawn.
- Add **one** short lesson "Set up a new company" (4–6 steps): First time switch → a Needed first step → This is
  right → Show N more → Check and go live → the "is live" card. Place it where the existing onboarding lessons live
  (find the precedent in data.js; do not invent a new section).

### 4.4 Place contract (optional, additive)

If and only if `publishPlace` accepts extra fields without breaking `hub_place` consumers, add `mode: "first" |
"later"` from `settings_hub.js` so the helper can say which mode the reader is in. If it is not cleanly additive,
skip it and say so in the report. Do not change `lenses`, `lens`, `switchTo`.

### 4.5 PayAI paragraph (`payroll_ai_engine.py` L191)

Append, in the same style: "A new company's Settings opens in First time: only the steps marked Needed first (Your
company, Access & delegation, Formula Engine, Approval Matrix on the main page; each menu's Settings page has its
own), the rest folded away under Ready with defaults; This is right confirms a step the system cannot check; Check
and go live lists what is done and what is left, and Go live is greyed until everything needed is done. After going
live the page opens in Later on, and the switch at the top moves between the two." Remove "Salary structures" if it
is still named anywhere in that prompt.

## 5. Tests

| # | Test |
|---|---|
| T1 | `gen_learn_data.py --check` clean. |
| T2 | `TestGuideTruth.test_02b…` and `TestLearnrevP4.test_c1…`: run before/after. Goal: pass for Settings. If they still fail for other screens, show that the remaining failure lines name no Settings place. |
| T3 | New `pb_learn` test: the `hub_settings` replica draws both modes, contains no "Salary Structures" and no "Statutory" card, and every `navAttr` target exists in `screens`. |
| T4 | New test: every "Settings › X › Y" place string in data.js names a group and step that exist in the real page's step list (read the step keys/labels from `pb_settings` registry data or a fixed list kept beside the test, with a comment where it came from). |
| T5 | New test in `pb_payroll_ai_insights`: the onboarding prompt mentions "First time", "Check and go live", and not "Salary structures". |
| T6 | Full suites of `pb_learn`, `pb_payroll_ai_insights`, `pb_settings` (if §4.4 touched it): before vs after failing-name diff — no new failing name. |
| T7 | No "Odoo" in any new or changed user-visible string (grep the diff). |

## 6. Browser walks (local, `sf_base` copy; SF9, SF36, SF37)

| # | Walk |
|---|---|
| W1 | Learn › open the Settings practice screen: Later on with At a glance, rail of seven groups; screenshot. |
| W2 | Press First time in the replica: Needed first / Ready with defaults (folded) / Finish; screenshot. |
| W3 | Play each of `newscheme`, `changeroute`, `currency`, `delegate` through the Settings step: spotlight lands. |
| W4 | Play the new "Set up a new company" lesson end to end, English and Vietnamese. |
| W5 | On the REAL Settings page, open the Learn helper: it names the page and group correctly (and the mode, if §4.4 shipped). |
| W6 | Ask PayAI (local, if configured; else skip and say so) "how do I set up a new company?" — answer mentions First time and Check and go live. |
| W7 | Console clean on all of the above; widths 1440 and 700 px. |

## 7. Release

1. Fetch; rebase onto latest `origin/19.1` (SF11: regenerate `learn_content.json`, re-run `--check`, bump
   `pb_learn` above upstream's).
2. Commit (feature-scoped, plain message), push `HEAD:19.1`.
3. Read `/opt/deploy-notes.md`. If a newer Codex release already shipped your commit, verify (hash + version)
   instead of re-releasing.
4. Otherwise `WHO="Opus SETTINGSFLOW P5" tools/release.sh looks "pb_learn pb_payroll_ai_insights[ pb_settings]" upgrade`
   (use `normal` if §4.4 touched `pb_settings`).
5. Verify on all five DBs: module versions, byte-identical trees, server log clean. On payobook.com as the QA user
   (memory `payobook-qa-login`; never write the password anywhere), open Learn → Settings practice screen; check
   console.

## 8. Report — `docs/handovers/settingsflow/SETTINGSFLOW_P5_REPORT.md`

Commits; tests before/after (names diff); T1–T7, W1–W7 results with what you saw; every lesson place change
(old → new); whether §4.4 shipped; release time + versions per DB; deviations; new gotchas (add them to the ledger
as SF38+); anything left for close-out. Push the report to `19.1` the same day.
