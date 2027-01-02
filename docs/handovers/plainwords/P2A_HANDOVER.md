# PLAINWORDS — P2a handover: field text for the other 11 screens (data only)

Read first: `PLAINWORDS_PROGRAM.md` (D3 wording standard and D4 tone B are the heart of this phase; white-label
rule; design bar), `PLAINWORDS_LEDGER.md`, then `sample_text.json` — the `.B` entries of the 21 sample fields are
the register to match exactly — and `P1_HANDOVER.md` §S1 for the content keys. Open
`docs/design/plain-wording-sample.html` in a browser to see A beside B; the owner chose B.

**White-label rule (binding):** "Odoo" never appears in any text a user can see.

Worktree: `gitlocal-worktrees/plainwords-text` (branch `plainwords-text`). Another agent is building P1 (the hover
card) in `gitlocal-worktrees/plainwords` at the same time. DO NOT touch that worktree, and do not touch the files
it owns: anything under `pb_learn/`, `docs/tutorial_poc/`, and the three sample manifests (`pb_payruns`,
`pb_payrun_wizard`, `pb_people`). You edit ONLY the `learn_manifest.py` of these 11 modules:
`pb_approval_config` (11 fields), `pb_clock` (1), `pb_dashboard` (7), `pb_formula_studio` (16),
`pb_govt_reports` (4), `pb_import` (4), `pb_pay` (4), `pb_payslip_review` (5), `pb_records` (6),
`pb_statutory` (7), `pb_time_hub` (6) — 71 fields. No code, no tests in other modules, no version bumps, no push,
no deploy, no server work.

## What to write, per field
Add to each field dict (all `{'en': …, 'vi': …}` unless noted), keeping every existing key untouched:
- `plain` — what the thing is and what it is for. Explain every payroll or system word the moment it appears.
  Paragraphs separated by a blank line (`\n\n`) where it helps. As long as needed; never trimmed.
- `example` — one worked example with real-looking names (Vietnamese given names such as An, Bình, Chi, Lan, Minh;
  companies such as "Payobook Logistics"; never a real customer, never "RIZE"), dates in late 2026, round amounts
  in đồng (or the screen's currency), and sums that are actually correct.
- `note` + `note_kind` (plain string `'mistake'` | `'know'` | `'do'`) — the common mistake and what happens, or the
  one thing worth knowing, or what to do about a warning.
- `values_when` `{value: {en, vi}}` for derived fields that have `values` — what each value means, in one or two
  plain sentences. For non-derived selection fields, fill / rewrite `choices_when` the same way (keys = the
  field's selection values; read them from the model's field definition).
- `example_short` — ONLY where the field is something the person types or picks on that screen: one line, e.g.
  "16 Dec 2026, the first day at work". `fill` — ONLY where a literal safe example value exists (plain string).

## Truth comes first
Every sentence must describe what the screen really does. Before writing a field, read: its existing manifest
entry (`how`, `filled_by`, `if_changed`, `used_by` and their `ref`s), the template / JS / model named in the
manifest's `templates` and `from` / `ref` keys, and the model field's own `help`. Do not invent behaviour, limits,
percentages, button names or menu paths: use the words that are on the screen (read them in the templates and
their Vietnamese in the `.po`). If you cannot establish what something does, write only what is certain and list
the field under "unsure" in the report.

## Vietnamese
Written with the same care as the English, not word for word: natural everyday Vietnamese a new payroll clerk
would understand, the same example, the screen's own Vietnamese labels for buttons and menus (from the module's
`i18n/vi_VN.po` and the manifest's existing `vi` strings).

## Checks (run them; put the output in the report)
1. A small script `docs/handovers/plainwords/tools/check_field_text.py` (write it): loads every
   `*/learn_manifest.py` by path (they are plain data — see how `docs/tutorial_poc/author/tools/export_manifests.py`
   loads them), and for the 11 modules asserts for all 71 fields: `plain`, `example`, `note` each have non-empty
   `en` and `vi`; `note_kind` valid; every `values` key has a `values_when` entry with both languages; no
   "Odoo" (case-insensitive) in any new text; no `en` text identical to its `vi`; no sentence over ~45 words;
   none of these words in `en` text without an explanation in the same field: "deduction(s)", "approver",
   "component", "scheme", "compute", "statutory", "accrual", "provision" (the check prints them as warnings to
   review by hand, it does not fail on them). Exit non-zero on a hard failure.
2. `python3 -m py_compile` on each edited manifest.
3. Read back ten fields at random and compare them against the screen's code once more.

## Commits and report
One commit per module (explicit paths), message e.g. "Explain the Approval Matrix fields in plain words, with
examples", ending with `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`. Then
`docs/handovers/plainwords/P2A_REPORT.md`: per module the field count done, the check output, the "unsure" list
with what you could not establish, three fields you consider the best and three the weakest (quoted in full, EN +
VI) so the designer can judge the batch, and any existing manifest text you found to be wrong about the screen.
Final message: a short summary of the same.
