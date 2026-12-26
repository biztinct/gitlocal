# PLAINWORDS — P2c handover: the rest of the English (lessons, answers, the old field lines)

Read first: `PLAINWORDS_PROGRAM.md` (D3 wording standard, D4 tone B), `PLAINWORDS_LEDGER.md`, `P2B_HANDOVER.md` and
`P2B_REPORT.md` (the mechanics you build on: `eg` on steps, `{k: "eg"}` in answers, how the rewrite was applied
in place keeping the old Vietnamese, the gates, §6 the per-station table of what is left, §5 old text found wrong),
`P2A_REPORT.md` §3 (unsure) and §5 (17 places where existing text is wrong about the screen), `P1B_REPORT.md`
(open items). The register to match: lessons L1 and L2 and the 24 rewritten answers in
`docs/tutorial_poc/author/data.js`, and `sample_text.json` `.B`.

State: everything up to P2b is LIVE on all databases (commit `d06c7e84c` on `origin/19.1`). Worktree
`gitlocal-worktrees/plainwords2`, branch `plainwords2`. Nobody else is working in these files.

**White-label rule (binding):** "Odoo" never appears in anything a user can see.

## Owner rulings
- Tone B everywhere: for a person who has never run payroll; every payroll or system word explained the moment it
  appears; everyday words; one idea per sentence; an example wherever possible; **never shorten an explanation to
  save room — as long as needed**.
- **English only.** Vietnamese is translated afterwards by Codex. Keep every existing `vi` string exactly as it is
  (stale); new Example lines are English only. Do not write Vietnamese.
- Truth before style: every sentence must describe what the screen really does.

## Scope
S1 **Lessons.** All 48 remaining lessons (333 steps) with their quizzes, in English tone B: `title` / `goal` /
`kicker` where they are jargon; each step's `look`, `means`, `affects`, `press`, `tip`, `consequence`, country
`variants`; an `eg` on every step where an example is possible (field steps get theirs from the field — do not
author one there). Quiz questions, options and explanations too.
S2 **Answers.** The 47 remaining answers (including the 7 for every screen: whatpage, whatnext, fixerror, practice,
compliance, howrun, firstday; and role variants): `p`, `steps`, `warn` reworded, one `eg` block each where an
example is possible. `match`, `showMe`, `src` untouched. Scenarios' `say` lines that a walkthrough shows: same.
S3 **The old lines on field cards.** The card's tabs still show the pre-P2a text: each field's `how` /
`filled_by` / `if_changed`, `used_by` labels, and `choices_when` / `values_when` written before P2a
(e.g. "Read-only. It changes when the payslips change: recompute the run after fixing the scheme."). Rewrite the
English of these for all 99 fields in tone B, short enough for a tab but with every word explained ("Read-only"
→ "You cannot type over this."). Shared constants such as `_RECOMPUTE` included. `ref` / `via` / `from` untouched.
S4 **Wrong text.** Correct every item in P2A_REPORT §5 and P2B_REPORT §5 that is help text (lesson, answer or
manifest), EN only. Leave product-screen strings and code faults alone; list them.
S5 **Run payroll › "What should these values do?".** The templates add-on (installed on every database) replaces
that question with "Compute now. Choose what to keep afterwards" and asks later, under Input changes. Read that
flow in the code; point the field's help at the element that really shows (P1b `target` / `labels` keys), and
rewrite `plain` / `example` / `note` so they describe what the person now sees and decides, EN (keep old VI).
S6 **PayAI onboarding prompt** still teaches the old pay-data choice and says "My turn" where the screen says
"My approvals" (P2B open item 3): correct it, keeping every safety rule; update its tests.
S7 **Translation export.** Re-run `export_for_translation.py` so `to_translate.json` holds every text whose
English changed or that lacks Vietnamese (scope data + manifests), and report the row count per kind.

## Non-goals
No Vietnamese. No renderer or layout changes (if a renderer bug blocks you, fix the smallest thing and report).
No help for forms without manifests (P3). No product-screen string changes. No version bumps, push, deploy, rebase.

## How to work
Split the stations among parallel sub-writers if you can, as P2a did, but run every gate yourself across the
whole and make all commits yourself. For each lesson / answer: read the screen's manifest and the code it names
BEFORE writing; use the screen's real button and menu words; examples with correct sums, late-2026 dates,
Vietnamese given names (An, Bình, Chi, Lan, Minh, Hà…), "Payobook Logistics"-style companies; never a real
customer, never "RIZE". Where you cannot establish what something does, write only what is certain and list it.

## Checks and tests
- `gen_learn_data.py` then `--check` clean; the language / step-shape gates pass; `vi_VN.po` unchanged.
- `check_field_text.py` extended to the rewritten old lines (no "Odoo", both languages still present, the jargon
  warnings reviewed by hand).
- Node suites and the Python source pins: unchanged or changed with a listed reason; Learn truth gate at 13
  offline or better (S4 should remove some — say which).
- A word-level audit script over ALL English help text (lessons, answers, manifests): list every occurrence of
  jargon that is not explained in the same step / answer / field ("recompute", "component", "scheme", "statutory",
  "deduction", "approver", "provision", "accrual", "variance", "retro", "read-only", "derived", "source field",
  "lens") — fix or justify each; put the final list in the report.
- Clone walk (own throwaway clone, recipe in P1_REPORT): play five lessons from different areas start to finish
  (payroll, people, time, settings, hiring) in the drawer and one on the Learn page; ask ten rewritten answers;
  open ten field cards and read all their tabs; Run payroll through the "Choose what to keep" step (S5); 390 px;
  console clean. Clean up and verify.

## Report
`docs/handovers/plainwords/P2C_REPORT.md`: counts done (lessons / steps / answers / field lines), the audit list,
"unsure" items, wrong-text items fixed and left, tests before / after, walk table, `to_translate.json` counts,
changed modules + release tier, three best and three weakest pieces quoted in full, new ledger rows (W40+).
Commits per station group with explicit paths, ending with
`Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`.
