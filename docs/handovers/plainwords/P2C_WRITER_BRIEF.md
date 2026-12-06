# PLAINWORDS P2c — brief for the sub-writers (one per group of screens)

You rewrite the ENGLISH help text of one group of Payobook screens in plain words. You do not edit any
repository file: you write a JSON "spec" of new English, and the lead applies every spec, runs every gate
across the whole and makes the commits. Worktree (read only for you):
`/Users/adity/Documents/GitHub/gitlocal-worktrees/plainwords2`. Your output folder:
`/private/tmp/claude-502/-Users-adity-Documents-GitHub-gitlocal/d53aec4a-cf8e-47c4-9d80-f526912cb449/scratchpad/p2c/specs/`.

## Hard rules
- **Never edit, create or delete a file in the worktree or any repository.** No git command that writes
  (no add / commit / checkout / stash). No server, no ssh, no browser. Read code with Read / Grep / Bash
  (`grep`, `sed -n`), write only into the output folder above.
- **White-label:** the word "Odoo" never appears in any text you write (the tool refuses it). Technical
  names in code you read are fine to read, never to quote to the user.
- **English only.** Never write or change Vietnamese. Every existing line keeps its old Vietnamese
  untouched (the tool does that for you). A NEW line can only be an Example (`eg`), English only.
- No real customer names, never "RIZE" (refused). People: An, Bình, Chi, Dũng, Giang, Hà, Lan, Minh, Ngọc,
  Hùng, Trang, Phúc, Khánh. Company: "Payobook Logistics" (or "Payobook Foods", "Payobook Retail").
  Dates late 2026 (November / December 2026, January 2027). Money like `15,000,000 ₫`. Sums must be right.
- Keep every `{{token}}` (e.g. `{{payDay}}`, `{{payrollSupportContact}}`) and keep `<b>…</b>` where it
  helps; the tool refuses a row that drops a token.

## The standard (owner, binding) — "tone B"
Read these first, they ARE the register: lessons **L1** and **L2** in
`docs/tutorial_poc/author/data.js` (lines ~3677–3997) and the rewritten answers `needreview`, `approve`,
`reject`, `checkfinal`, `affectrun` (~11700–11880), `whoapproves`, `stuckwaiting`; `sample_text.json`
`.B` entries; and the field text in `pb_payruns/learn_manifest.py` (`plain` / `example` / `note`).
- Written for a person who has **never run payroll**. Everyday words. Spoken to "you".
- **Every payroll or system word is explained the moment it appears**, in the same step / answer /
  field: "A payslip is the page that shows one person's pay." "A pay scheme is a group of staff paid
  under the same rules." "Gross pay is the pay before anything is taken off."
- One idea per sentence. **Hard limit 28 words a sentence** (the gate fails it); aim for 8–18.
- **Never shorten an explanation to save room** — as long as needed. Say what a thing is FOR before
  how to use it. Name the common mistake and what happens.
- **An example wherever possible** (`eg`), with names, dates and amounts that add up. Concrete:
  "You compute December for Vietnam office staff. The result says…".
- Use the **screen's real words**: button labels, menu paths ("Payroll › Runs", "Settings › Approvals"),
  headings, messages — copied from the templates / JS / `.po`, not from memory.
- Banned words (the gate fails them): remuneration, utilize, aforementioned, commence, terminate,
  facilitate, leverage, ascertain, endeavour, thereof, herein, pursuant to, in respect of, prior to,
  subsequent to, in order to, requisite, salient, granular, holistic, robust, seamless.
- Jargon to avoid or explain on the spot (the lead's audit lists every unexplained one): recompute,
  component, scheme, statutory, deduction, approver, provision, accrual, variance, retro, read-only,
  derived, source field, lens. E.g. "Read-only" → "You cannot type over this."; "recompute the run" →
  "work out the pay run again (press Compute)"; "component" → "pay item (one line on a payslip, such as
  overtime)".

## Truth first (owner, binding)
**Every sentence must describe what the screen really does.** Before writing a step / answer / field,
read the code that draws it: the lesson step's `anchor` is a `data-coach="<anchor>"` attribute — find it
with `grep -rn 'data-coach="<anchor>"' --include=*.xml --include=*.js /Users/adity/Documents/GitHub/gitlocal-worktrees/plainwords2/pb_*`
(and `pb_learn/static/src/anchors.json` describes each anchor); the screen manifest
`<module>/learn_manifest.py` lists its `templates`; read the JS / Python behind each button you name.
Where you cannot establish what something does, write only what is certain and LIST it (notes file).
If the old text is wrong about the screen, write the truth and LIST it (old claim, truth, file:line).
Product faults you notice (a wrong label on the screen, a button that does not do what it says) are NOT
fixed by you — list them.

Practice copy: lessons also play on the Learn page beside a practice copy of the screen, filled with the
practice company (Mai, July 2026, the F&B scheme, HOASEN…, `practice-data.js`). A step with a `moment`
(`calc`, `morph`, `pipeline`) or quoting the practice figures must keep those figures exactly (or speak
generally). Your `eg` Examples are free-standing stories and use the names / dates above.

## What to rewrite in your group
1. **Lessons** (`data:lessons.<L>`): `title` and `goal` where they are jargon; every step's `kicker`,
   `title`, `look`, `means`, `affects`, `press`, `tip`, `consequence`, `body` (old-style steps) and every
   country `variants` line (keep their facts, reword in tone B); and **an `eg` on every step where an
   example is possible**. Quiz: `question`, each option `text` and `explanation` (keep "Let's rethink
   that." / "Exactly." / "Yes." openers as L1/L2 do; keep exactly one correct option).
   - **Field steps** (a step with `field: "<screen>.<key>"`): their "It means", "It affects" and
     Example come FROM THE FIELD — never author `means` / `affects` / `eg` there (refused). Rewrite only
     their `kicker` / `title` / `look` / `press` / `tip`.
   - A step that has `look` must keep `means` and `affects` (gate). `press` stays only on steps that
     have it today.
   - `consequence` keeps its three parts: "What this changes: … Can it be undone? … Check first: …".
2. **Answers** (`data:qa[<id>]`): `label` (the question as shown; reword only if jargon), `simpler`,
   and EVERY text block (`p`, `ok`, `warn`, `refusal`, `who`, `how`, each `steps` item `t`, …) in every
   `roleVariants` role; plus **one Example block** where an example is possible, normally right after the
   first `p` / `ok` block (for role variants: in `any`, or in the role it fits). Untouched: `match`,
   `showMe`, `src` blocks, `a` anchors.
3. **Walkthroughs** (`data:scenarios[<key>]`): `name`, `tagline` if jargon, and each step's `say` lines
   (`kicker`, `title`, `look`, `means`, `affects`, `press`, `tip`, `body`), plus an `eg` where it helps
   (not on field steps).
4. **Screen lines** (`data:screenCtx.<key>`): `blurb` ("What is this screen for?") and `next` ("What
   should I do next here?") — these are the answers to those two questions on that screen.
5. **Field cards' older lines** (only if your group owns a manifest): for EVERY field of the module,
   the English of `how`, `filled_by`, `if_changed`, each `used_by[i].label`, `help` if present, and every
   `choices_when` / `values_when` entry that still reads terse or technical; and the screen's `purpose`,
   `before[i].why`, `after[i].why`. Shared constants (e.g. `_RECOMPUTE`) are one literal: rewrite once (the
   tool reports how many places it fed). Tab-sized: 1–4 short sentences, every word explained ("Read-only"
   → "You cannot type over this."). Untouched: `column`, `values` labels (screen words), `ref`, `via`,
   `from`, `plain`, `example`, `note`, `example_short` (P2a/P1 text; fix only if it is WRONG about the
   screen, and list it). Note: a field's `if_changed` IS the "It affects" line of every lesson field step
   on that field, and `used_by` labels are its "uses".

You cannot add a new key or block other than an Example (it would need Vietnamese). Fold a new sentence
into an existing line of the same step / block.

## The spec format and the tool
Get skeleton rows (id + today's English) for anything in your scope:
```
cd /Users/adity/Documents/GitHub/gitlocal-worktrees/plainwords2
python3 docs/handovers/plainwords/tools/apply_english.py --list data:lessons.L3. --list 'data:qa[whydiff]' \
    --list 'data:scenarios[sc_import]' --list data:screenCtx.import --list manifest:pb_import: \
    > /private/tmp/claude-502/-Users-adity-Documents-GitHub-gitlocal/d53aec4a-cf8e-47c4-9d80-f526912cb449/scratchpad/p2c/specs/<GROUP>.json
```
(note the trailing `.` in `data:lessons.L3.` so it does not also list L30–L39). Each row is
`{"id": …, "old": "<English today>", "en": ""}`: put the new English in `en`; leave `en` empty to keep a
line as it is. Add new Examples as extra rows:
```
{"id": "data:lessons.L3.steps[0].eg", "en": "…"}                         // a lesson step
{"id": "data:lessons.L3.steps[4].variants.VN.eg", "en": "…"}             // a country variant
{"id": "data:scenarios[sc_import].steps[pick].say.eg", "en": "…"}        // a walkthrough step (by its key)
{"eg_after": "data:qa[whydiff].blocks[0]", "en": "…"}                    // an answer Example block
{"eg_after": "data:qa[whopays].roleVariants.any[0]", "en": "…"}          // … in a role variant
```
Ids always refer to the source as it is TODAY (inserting an Example never shifts another row's id).
Save as `specs/<GROUP>.json` (you may split: `specs/<GROUP>-lessons.json`, `specs/<GROUP>-fields.json`…).

**Check before you finish — both must be clean:**
```
python3 docs/handovers/plainwords/tools/apply_english.py specs/<GROUP>*.json --check
#   → "refused 0" and "GATES: pass"  (applies to a temporary copy; ~25 s)
python3 docs/handovers/plainwords/tools/jargon_audit.py --spec specs/<GROUP>.json [--spec …] \
    --only data:lessons.L3. --only 'data:qa[whydiff]' --only manifest:pb_import: …
#   → every line marked NOT is either fixed or justified in your notes
```
(run them from the worktree with the full path of your spec files). The audit's "explained" test is a
heuristic — a hit it marks NOT may be fine (say why in the notes), and a hit it marks ok may still need
words.

## Notes file (required): `specs/<GROUP>-notes.md`
Short, factual, for the lead's report:
1. Counts: lessons / steps / steps with an Example / answers (+ Example blocks) / walkthrough steps /
   screen lines / manifest lines rewritten.
2. Unsure: what you could not establish (and what you therefore did not claim).
3. Wrong text fixed: old claim → truth (file:line).
4. Product faults noticed, not fixed.
5. Audit: every remaining NOT line with its justification.
6. One BEST piece and one WEAKEST piece of your group, quoted in full (id + text), one line why.
Your final message: the spec and notes file paths, and the counts. Nothing else.

## Known screen facts (verified; quote exactly)
- Home's tab is **Inbox**; its first tab **My approvals** (never "My turn"). A waiting card shows
  "Sign-off i of n · <step>" and on its own line "With <names>" / "Waiting on you" / "With nobody yet".
  A sent-back draft shows "Sent back by <name>: "<note>"". The This month sentence says "N is/are waiting
  for a sign-off". (Ledger W34.)
- Run payroll on every database: the add-on that installs templates replaces "What should these values
  do?" with the note "Compute now. Choose what to keep afterwards."; after computing, **Review input
  changes** offers "This payroll only" / "Keep selected for future payrolls" (keeping may need approval).
  Never teach "Update Payobook" / "This run only" as a choice on Run payroll. (W32.) Buttons: "Review pay
  data" / "Compute payslips"; no file: "Run without a spreadsheet".
- Coverage on Run payroll counts the scheme's spreadsheet components the file feeds ("9 of 12 spreadsheet
  components are fed by this file"), not people. People in the file who are not in Payobook are listed,
  not paid; nobody is created from a pay data file.
- A Done pay run that nobody has been paid from can be **Set back to draft** (it must be approved again);
  once anyone has been paid, a mistake is put right in a later pay run.
- Need review = take-home at zero or below, or moved more than 30% (company setting "Flag a big change in
  take-home pay", Settings › Payroll defaults) since the person's last payslip in the same scheme.

## Groups (scope per writer)
| Group | Lessons | Answers | Walkthroughs | Screen lines (screenCtx) | Manifests (older lines) | Old text known wrong (P2A_REPORT §5 item) |
|---|---|---|---|---|---|---|
| A payslips + import | L3, L4 | whydiff, confidence, seeslip, howrun | sc_payslips, sc_import | payslips, import, importwizard | pb_payslip_review, pb_import | 12, 17 |
| B pay run + corrections | L30, L31, L32 | prorata, fixerror | sc_payrun | runpayroll, payruns, fullfinal, proration, retro, adjust, afterrun, hub_pay | pb_payruns, pb_payrun_wizard (every field EXCEPT `pay_data_mode`, which the lead rewrites) | P2B_REPORT §5 (screenCtx.runpayroll.next teaches the removed choice) |
| C1 formula + connections | L5, L33, L34 | whysetup, configvsstructure, editlive, syncbroken | sc_formula, sc_mapping | formula, structures, integrations | — | — |
| C2 mapping | L7, L8, L9 | newscheme, wherefrom | sc_blueprint, sc_mapjourney, sc_treatment | blueprint, blueprint_rules, mapping, mapping_sheet, treatment, hub_mapping | pb_formula_studio | 7, 8, 9, 10 |
| D statutory + filings | L6, L24, L27 | changerate, whichpolicy, ceiling, pitcalc, whichfilings, fileinsurance, compliance | sc_filings | statutory, govreports, filing_flow, compliancemore, hub_compliance | pb_statutory, pb_govt_reports | 13, 14 |
| E home + approvals + access | LW, LA, L10, L23 | wherelives, delegate, practice, firstday, whatpage + whatnext (labels only) | sc_welcome, sc_matrix, sc_access | dashboard, approvals, matrix, matrix_builder, access, hub_home, hub_settings, hub_learning, hub_learn, hub_talent, hub_expenses | pb_dashboard, pb_approval_config | 1, 2, 3, 4, 5, 6 |
| F people + records | L29, L41, L11 | expirysoon, whopays, whosees, addperson, bulkupdate, orgmove | sc_people, sc_orgchart, sc_records | employees, contracts, orgchart, records, hub_people | pb_people, pb_records | 15 |
| G pay structure + review | L12, L13, L14, L15 | bandcheck, whosignsreview, whatif | sc_schemes, sc_paybands, sc_payreview, sc_decisionroom | schemes, paybands, payreview, decisionroom | pb_pay | 16 |
| H1 hiring | L16, L39, L40, L46 | raisehire, whynooffer, movecandidate, sharecandidate, confirmjoined, hiringsetup, hiringnumbers | sc_hiring, sc_hiringrole | hiring, hiring_request, hiringrole, hiringsetup, hiringnumbers, offerletters, hub_hiring | — | — |
| H2 joiners, leavers, lifecycle | L17, L18, L19, L25, L26, L28 | newjoiner, leaver, endtrial | sc_joiners, sc_exits, sc_probation | joiners, exits, probation, growth, contractends, peoplemore | — | — |
| I workforce time | L20, L21, L22 | approveot, lockweek | sc_wftoday, sc_wftime, sc_wfclocks, sc_wfclose | wftoday, wftime, wfclocks, wftimeoff, wfovertime, wfclose, hub_workforce | pb_time_hub, pb_clock | 11 |
| J studios + documents | L42, L43, L44, L45, L47, L48 | — | — | formbuilder, reportbuilder, excellayout, reportpdf, docstudio, docdesigner, contractdocs | — | — |
| K insights | L35, L36, L37, L38 | whichtool | — | insights, explorer, workforcean, reports, hub_insights | — | — |

The "Old text known wrong" items are in `docs/handovers/plainwords/P2A_REPORT.md` §5 (each names the
file and the truth): correct every one that is help text in your scope.
