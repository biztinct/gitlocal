# PLAINWORDS — handover to Codex: finish the plain help everywhere

Written 2026-12-06 by Fable for Codex. Owner decision the same day: **Codex completes all remaining PLAINWORDS
work** — field help for every remaining screen, the remaining lessons and answers, the older lines on the field
cards, and all Vietnamese. What is described below as "live" is on `origin/19.1` at `d06c7e84c` and released to all
five databases.

Read in this order before you write a word:
1. this file;
2. `PLAINWORDS_PROGRAM.md` (owner decisions D1–D5, the wording standard, the white-label rule, the design bar);
3. `PLAINWORDS_LEDGER.md` (W1–W20, W30+; and the older ledgers it names);
4. the reports: `P1_REPORT.md`, `P1B_REPORT.md`, `P2A_REPORT.md`, `P2B_REPORT.md` (how everything was built,
   tested and walked; lists of text found wrong; open items);
5. open in a browser: `docs/design/field-help-poc.html` (the chosen design) and
   `docs/design/plain-wording-sample.html` (tone A beside tone B — **the owner chose B**);
6. the repository `CLAUDE.md` (deploy contract, 19.1 is the main branch, one addons directory, never `abm`).

## 0. Standing rules (binding)
- **White-label:** the word "Odoo" must never appear in anything a user can see — labels, help text, examples,
  tooltips, toasts, translations. Technical identifiers, comments, logs and these docs are exempt.
- **Truth before style.** Every sentence describes what the screen really does. Read the screen's template, JS and
  model before writing. EXISTING HELP TEXT IS NOT EVIDENCE: the approved sample for "Coverage" was wrong because it
  trusted the old help (it counts spreadsheet columns, not people). Where you cannot establish a behaviour, write
  only what is certain and list the item under "unsure" in your report.
- No real customer names, never "RIZE", in any example. People: An, Bình, Chi, Dũng, Giang, Hà, Lan, Minh, Ngọc,
  Hùng, Trang, Phúc, Khánh. Companies: "Payobook Logistics", "Payobook Foods", "Payobook Retail". Dates late 2026 /
  January 2027. Money like `15,000,000 ₫` (or the screen's own currency). Every sum must be arithmetically right.
- The repository is public: no passwords, no customer data, nothing from `RIZE/` or `outputs/`.
- Everything lands on `origin/19.1` (never force-push); release with `tools/release.sh` per `CLAUDE.md`; verify
  content and versions; bump the manifest version of every module you change. Browser validation on a real
  screen is mandatory before you call a batch done. Never deploy to `abm`.
- Chrome labels (buttons, tab names) stay short. HELP TEXT is exempt from concision: never shorten an explanation
  to save room.

## 1. The wording standard — "tone B" (the owner's choice)
Written for a person who has **never run payroll**.
- Everyday words, spoken to "you". One idea per sentence. A sentence may be long if it carries one idea.
- **Every payroll or system word is explained the moment it appears**, in the same field / step / answer, even if
  another field already explained it (people land anywhere).
- Say what a thing is FOR before how to fill it in.
- **An example wherever one is possible**, with names, dates and amounts, and sums that work.
- Name the common mistake and what happens next; or the one thing worth knowing; or what to do about a warning.
- Comparisons where they help ("three stops on a journey").
- Vietnamese is written with the same care, not word for word (see §6).

Word swaps that define the register (use the left side only when the screen itself prints it, then explain it):

| Office / system word | Tone B |
|---|---|
| approver, sign-off | the people who check payroll; the person who must say yes |
| deductions | money taken out of pay, such as tax and insurance |
| net pay | the money your staff really receive (take-home pay) |
| gross pay | what staff earn before anything is taken out |
| payroll scheme | a group of staff paid by the same rules ("In Payobook each group is called a payroll scheme") |
| component | one line of pay, such as the wage, an allowance or the tax |
| compute / recompute | work the pay out (again) |
| read-only / derived | you cannot type over this; the system works it out for you |
| cancelled / rejected | thrown away, with every payslip in it |
| fallback value | the standard figure set up for that item |
| running contract | a contract that has started and has not finished — in use today |

### Compare: the same field three ways
`People › Running contracts`
- **Before (do not write like this):** "Contracts that are running now, counted over every contract. Press it to
  list the people who have one. Read-only. It follows each contract's status."
- **Tone A (rejected as not simple enough):** "A running contract is a contract that has started and has not ended,
  so it is in force today. This is the number of them. Press it to list the people who have one. It matters because
  only people with a running contract are included when you start a new pay run."
- **Tone B (write like this):** "A contract is the agreement between your company and one employee. It says when
  they start, when they finish, and what they are paid. / A running contract is one that has started and has not
  finished. In other words, it is in use today. This number counts them. Press it to see the people. / This is
  important: when you run payroll, the system pays only the people who have a running contract."
  **Example:** "You have 275 staff. 268 have a contract in use today. 5 are new and their contracts start next
  month. 2 had contracts that finished last week. Running contracts shows 268."
  **Common mistake:** "Do not think everyone on the list will be paid. The other 7 people will not be paid until
  their contract starts or you renew it."

### Compare: a lesson step
- **Before:** look "On a waiting card: the step it is at, and who it is with." means "That line answers who to
  chase. It is read from the run's approval route."
- **Tone B:** "Look at any card in the Waiting for approval column. It shows a name. That is the person who must
  check the pay run now. / This is useful when a pay run seems slow. You do not have to guess who has it or message
  everyone. You read the name and ask that one person." **Example:** "The card says … With Đặng Thu Hà. This means
  the first check is finished and Ms Hà has it now. She is the one to ask."

### Compare: an answer
- **Before:** "Because the person on its current step has not decided yet. The card on Payroll › Runs names them —
  start by asking that person."
- **Tone B:** "Waiting does not mean something is broken. It means one person has not looked at the pay run yet.
  The card shows that person's name. Ask them first. / If that person is away, you do not have to wait for them…"
  + an Example block.

**Live exemplars — match these, they are the standard:** every `plain` / `example` / `note` in the 17
`*/learn_manifest.py` files (99 fields; start with `pb_payruns`, `pb_people`, `pb_statutory`,
`pb_formula_studio`); lessons **L1** and **L2** and the 24 rewritten answers in
`docs/tutorial_poc/author/data.js`; `sample_text.json` (`.B`). `P2A_REPORT.md` §4 quotes three best and three
weakest fields in full — aim above the best.

## 2. What exists (do not rebuild)
- **The hover card** (`pb_learn/static/src/coach/field_info.js`, renderer `fieldCardHTML` in `guide_panel.js`):
  a label with help gets a dotted underline; pointer rest 320 ms opens the card (meaning → amber Example → tabs
  Choices / What it changes / Where it comes from / the note → Show me, Ask PayAI); line under a box while typing
  (`example_short`); pin, docked side panel ≥ 1280 px; one-time hint; "Show field help" in PayAI's "…" menu. No
  product template imports it (W1). Guide switch `pb_learn.guide_enabled` gates it.
- **Manifest keys per field** (all text `{'en': …, 'vi': …}`): existing `key`, `column`, `field` or
  `derived: True`, `how` / `filled_by`, `if_changed`, `used_by[{label, ref, via}]`, `values`, `choices_when`,
  `anchor`; PLAINWORDS: `plain`, `example`, `example_short`, `note` + `note_kind` (`mistake` | `know` | `do`),
  `values_when`, `fill`, and the finder's `labels` (extra on-screen spellings, `{n}` = a number with currency),
  `target` (CSS inside the anchor, or page-wide with a leading `:root `), `info: False` (mark a chip / tab / button
  itself, no (i) inside). `_field_cards` in `pb_learn/models/learn_guide.py` passes them through.
- **Screens.** A manifest is `MANIFESTS['<screen key>']` in the owning module's `learn_manifest.py`; pb_learn
  imports it from every loaded module (`learn_guide.py` 100–140). The screen key must be one the helper can ground
  on: the `screens` list in `docs/tutorial_poc/author/data.js` (77 today; `_resolveScreen` in `coach.js` ~573
  matches the current action's tag / xml-id / model, and hub tabs through the published place). **17 screens have
  manifests** (approvals, dashboard, employees, formula, govreports, import, mapping, matrix, payreview, payruns,
  payslips, records, runpayroll, statutory, treatment, wfclocks, wftime). About 150 client screens exist.
- **Lessons and answers:** `docs/tutorial_poc/author/data.js` → `gen_learn_data.py` → `--check` →
  `pb_learn/static/content/learn_content.json`. Steps: `look` / `means` / `affects` / `press` / `tip` /
  `consequence` / `variants` and the new `eg` (Example; the ONLY key allowed with English alone). A FIELD step
  (`field: "<screen>.<key>"`) takes `means` and `eg` from the manifest field — never author them there. Answers:
  blocks `p`, `eg`, `steps`, `warn`, `src`.
- **Gates:** the Learn truth gate (`pb_learn/tests/guide_truth.py`, offline runner described in the reports — 13
  known errors, do not add any), the anchors registry, the generator's language / step-shape gates,
  `docs/handovers/plainwords/tools/check_field_text.py`, node suites in `pb_learn/tests/js/`
  (`field_help` 198, `plainwords_p2b` 29, `calm` 95, `calm2` 109, `guide_panel` 127, `lesson_panel` 118,
  `library` 107) and `pb_payai_actions/tests/js/` (`client_fix` has 1 known failure).
- **Tools** (`docs/handovers/plainwords/tools/`), all tested 2026-12-06:

  | Tool | What it does | Tested by |
  |---|---|---|
  | `apply_english.py` | Rewrites ENGLISH in place and keeps the Vietnamese exactly as it is, in lessons, answers, walkthroughs and manifests. Adds an Example to a step (`…steps[3].eg`), a country variant, a walkthrough step, or after an answer block (`eg_after`). Refuses: a stale `old`, the brand word or "RIZE", a dropped `{{token}}`, an Example on a field step, any new key that is not an Example, an empty text. | `test_apply_english.py` — 34 checks; plus one real run through the generator and its `--check` |
  | `jargon_audit.py` | Lists every use of a jargon word in English help, per unit (one step, one answer, one field), marked explained / NOT explained in that unit. Today: 929 units, 794 hits, 529 not explained — that list is the to-do for workstreams B and C. | run in every mode (`--only`, `--spec`, `--json`) |
  | `export_for_translation.py` | Writes `to_translate.json`: every text with no Vietnamese, or whose English is new or changed since the pinned base and is not yet recorded as translated. Today: **714 rows** (data: 208 changed, 31 new, 40 with no Vietnamese; manifests: 28 changed, 391 new with the earlier builders' unreviewed Vietnamese; chrome: 16). | `test_translation_tools.py` — 0 failures |
  | `apply_translation.py` | Writes `{id, vi}` rows back; refuses a row whose English changed since it was translated; records each row in `translated.json`. | same |
  | `check_field_text.py` | Manifest field text: both languages present, no brand word, valid note kind, every value explained. | run on all manifests |

  How to use them:
  ```
  T=docs/handovers/plainwords/tools
  python3 $T/apply_english.py --list data:lessons.L3 > spec.json        # skeleton: id + today's English + empty "en"
  python3 $T/apply_english.py --list "data:qa[whydiff]" --list manifest:pb_import
  #   fill each "en"; a row left empty is kept as it is; add Example rows:
  #   {"id": "data:lessons.L3.steps[0].eg", "en": "…"}      {"eg_after": "data:qa[whydiff].blocks[0]", "en": "…"}
  python3 $T/jargon_audit.py --spec spec.json --only data:lessons.L3    # the audit AS IF the spec were applied
  python3 $T/apply_english.py spec.json --check                         # temporary copy + the generator's gates
  python3 $T/apply_english.py spec.json                                 # write
  python3 docs/tutorial_poc/author/tools/gen_learn_data.py && python3 docs/tutorial_poc/author/tools/gen_learn_data.py --check
  python3 $T/test_apply_english.py && python3 $T/test_translation_tools.py
  # Vietnamese:
  python3 $T/export_for_translation.py                                  # → to_translate.json
  python3 $T/apply_translation.py rows.json                             # rows: [{"id", "vi", "en"}]; then commit translated.json
  ```
  Two things fixed while testing, so you do not meet them:
  - **The translation export used to compare with `origin/19.1`.** Once the rewritten English was released there
    it listed almost nothing, although the Vietnamese beside it was still the old one. It now compares with a
    PINNED commit (the last one before the rewrite, `BASE` in the tool) and skips only what `translated.json`
    records. A row comes back by itself if its English changes after it was translated. Reviewing a row that is
    already right? Apply it unchanged — that records it.
  - `jargon_audit.py --only data:lessons.L2` also took lessons L20–L29; a prefix now ends at a path boundary.
  A manifest text can only be REWRITTEN by `apply_english.py` (new manifest keys and new fields are written by
  hand in the manifest, in both languages or English first — then export lists them as having no Vietnamese).
- `P2C_HANDOVER.md` (the plan for workstreams B–D) and `P2C_WRITER_BRIEF.md` (the brief for one writer per group
  of screens: the rules, the register, the spec format) were written by the interrupted run and read through
  since; the brief's spec format is the one the tested tool takes.

## 3. Workstream A — field help for every remaining screen (the owner's priority)
The owner opened the employee side panel, the joiner panel and a pay run's own page, pointed at labels and found
nothing. Help was never written there. Close that gap, screen by screen, most-used first.

**A0 Inventory first.** Write `tools/screen_inventory.py`: every client action / hub tab / side panel / wizard the
product draws, its module, whether a screen key and a manifest exist, and a rough count of labelled things on it.
Commit the table (`SCREEN_INVENTORY.md`) and keep it current — it is the progress report the owner reads.

**A1 Order.**
1. The three the owner sent: the **employee side panel** opened from People (tabs Profile, Personal, Job,
   Pay & tax, Company details, Documents, Résumé…; tiles Monthly wage, Department, Manager, Cost centre, Joined,
   Email, Phone, Contract dates, On record; chips Bank on file, PIT number missing, SI: Review required; header
   chips Paid by, Advance, Safety group); the **Joining board** and its joiner panel (status chip, Copy link, Show
   a code, each "What they sent" section: Personal details, Emergency contact, Aadhaar, PAN, Tax regime, UAN and
   ESI, Bank account, and the country variants); the **pay run's own page** (the header chips, the five stages
   Prepare / Check / Approve / Pay / Send payslips, Take-home pay this run, Take-home / Deductions / Company
   contributions / Total cost, every line of the checklist such as "Who signs it off is not settled", Downloads,
   More, Send for approval).
2. Daily screens: the payslip and its breakdown, Contracts board and the contract panel, Add employee (every
   step), the approvals inbox request, time off, overtime, attendance close, the pay & deliver step, Results.
3. Set-up screens: Workforce setup, Leave policies, payroll schemes, pay bands, approvals set-up, access,
   integrations, form / report / document studios.
4. Everything else in the inventory, including the employee's own pages (My Payobook) and hiring.

**A2 Per screen.** (a) Make the helper ground on it: an existing screen key, or a new `screens` entry in data.js
(follow a neighbour; a panel that opens over a screen belongs to that screen's manifest — target its labels with
`:root ` selectors). (b) Add / extend the manifest in the owning module: `purpose`, `path`, `templates`, and one
field entry per thing a person can read or change — label, tile, chip, column, warning line, button whose effect
is not obvious. (c) For each field write `plain`, `example`, `note` + `note_kind`; `values_when` / `choices_when`
for every value; `how` / `filled_by` / `if_changed` / `used_by` in tone B (short, but every word explained);
`example_short` for things typed or picked; `labels` / `target` / `info` until the marker shows. (d) No product
template edits for help (W1). If an element cannot be selected without one, add the smallest stable hook
(`data-coach="…"`, registered in `pb_learn/static/src/anchors.json`) in the product template and say so in the
report. (e) Truth-gate refs (`ref: 'module/file.py:symbol'`) must resolve.

**A3 Verify per screen, in a real browser:** every field's marker shows and its card opens on hover, in English
and Vietnamese UI; nothing else on the screen stopped working (a marked button still presses, a header still
sorts); 390 px touch; console clean; with the Guide switch off nothing shows. Keep the P1b-style table
(reachable / only in state X / not on screen and why) in your report.

## 4. Workstreams B–D — the rest of the English (plan: `P2C_HANDOVER.md`)
- **B. The older lines on the 99 existing field cards.** The tabs still show pre-PLAINWORDS text (`how`,
  `filled_by`, `if_changed`, `used_by` labels, older choice texts, shared constants such as `_RECOMPUTE`:
  "Read-only. It changes when the payslips change: recompute the run after fixing the scheme."). Rewrite in tone B.
- **C. Lessons and answers.** 48 lessons / 333 steps (with quizzes) and 47 answers remain (`P2B_REPORT.md` §6 has
  the per-station table). Tone B, an `eg` on every step and answer where an example is possible.
- **D. Corrections.** Every help-text item in `P2A_REPORT.md` §5 and `P2B_REPORT.md` §5; Run payroll › "What
  should these values do?" (the templates add-on replaced the question with "Compute now. Choose what to keep
  afterwards" — point the help at what shows and rewrite it); PayAI's onboarding prompt (old pay-data choice,
  "My turn" → "My approvals") without weakening any safety rule.
- Run `tools/jargon_audit.py` over ALL English help; fix or justify each NOT-explained hit (529 today).

## 5. Things found on the way that are NOT help text (report, do not fix unless the owner asks)
Home's average net per person may count foreign-currency runs' people but not their money; the Payslips screen
always shows ₫; Payslips totals may include rejected payslips and count a subtotal twice; "Show me" on an answer
scrolls about 5,500 px past its card; Run payroll says a draft "can be deleted" on a board with no delete control;
Pay runs lane titles stay English in the Vietnamese UI; a few machine-translated labels in attendance / statutory
`.po` files.

## 6. Workstream E — Vietnamese, for everything
- Scope: every text exported by `export_for_translation.py` (714 rows today, plus all you write in A–D). The 99 fields' `plain` / `example` / `note` already have Vietnamese written by the earlier
  builders and **never reviewed by a native speaker** — review and correct them in the same pass.
- Standard: natural everyday Vietnamese a new payroll clerk understands; the same example, names and amounts; the
  SCREEN'S OWN Vietnamese words for every button, menu, tab and status (read them in each module's
  `i18n/vi_VN.po` and the manifests' existing `vi` strings — a button must be called the same thing in the help
  as on the screen); explain payroll terms the way tone B does; no English left inside a Vietnamese sentence
  except product names and what the screen prints in English.
- Mechanics: export → translate into `{id, vi, en}` rows → `apply_translation.py` (it refuses stale rows and
  records the rest in `translated.json` — commit it) → regenerate → gates. The 391 manifest rows marked `new`
  already carry Vietnamese: review each, correct or keep, and apply it either way so it is recorded. `pb_learn/i18n/vi_VN.po` must not shrink (ledger C6: run the vi overwrite guard after any
  regeneration). Keep a glossary file (`VI_GLOSSARY.md`: English term → the Vietnamese used, with the screen
  string it comes from) and apply it consistently.
- The owner said not to worry about what Vietnamese users see in the meantime: ship English as soon as it is
  ready; Vietnamese follows as its own releases.

## 7. Batches, tests, releases, reports
- Work in batches the owner can see: one screen group (or one lesson station group) per batch → gates → browser
  walk → push to `19.1` → `tools/release.sh normal <modules>` → verify → a short report.
- Per batch run: `py_compile` on edited manifests; `check_field_text.py` (extend its module list as you add
  screens); `gen_learn_data.py` + `--check`; every node suite listed in §2 (same counts or a listed reason); the
  offline truth gate (≤ 13 errors, same list or shorter); on a server clone or the live demo database `payobook`
  the browser walk of §A3. New help must fail no existing test; add tests where you add mechanics.
- Report per batch in `docs/handovers/plainwords/CODEX_REPORT_<n>.md`: what was written (screens, fields, lessons,
  answers, rows translated), the reachability table, the "unsure" list, text found wrong, tests before / after,
  release id and versions, three best and three weakest pieces quoted in full (EN + VI). Add a ledger row for
  every new trap (W50+).
- **What to tell the owner** (he does not read code): plain English, the words on the screen, no file paths, no
  internal codes; lead with what he can now do on which screen; say plainly what was not checked.

## 8. Definition of done
Every screen in the inventory has hover help on every labelled thing a person reads or changes, in English and
Vietnamese, in tone B with an example; all 50 lessons and all answers are in tone B with examples, in both
languages; the old card lines are rewritten; the corrections in §4 D are made; the jargon audit is clean or
justified; the truth gate has no new errors; every batch was walked in a browser and released; the inventory
table shows 100 %.
