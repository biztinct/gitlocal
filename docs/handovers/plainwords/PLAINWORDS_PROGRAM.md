# PLAINWORDS — plain help everywhere, and field help on hover (program)

Owner brief 2026-12-06 (second half of the PAYAI CALM request): help text must be easy enough for a layman and a
novice — field help, lessons AND coaching answers; sentences need not be short ("do not compromise on the
explanation; keep it as long as needed, in easy language"); an example wherever possible; field help must be
reachable by hovering a field label, without going to PayAI and picking the field from a list; premium, highly
intuitive UI; reuse existing work where it fits.

Method: Fable designs each phase and WRITES THE USER-FACING TEXT; an Opus agent builds, tests and self-reviews in
the worktree `gitlocal-worktrees/plainwords` (branch `plainwords`); Fable reads the report and ships. Agents never
push, deploy or bump versions.

## Owner decisions (binding)
- D1 Field help = **Option 1 hover card** of `docs/design/field-help-poc.html` (clickable; it IS the visual spec),
  plus **the one-line example under the box while typing** (from Option 2) and **the pin** that keeps help open at
  the side and follows field by field (from Option 3).
- D2 The PayAI window keeps its layout (PAYAI CALM D1–D4 still bind). Its Fields card stays as the "all fields of
  this screen" list and shows the SAME new text. Only one side panel at a time: PayAI docked wins over pinned help.
- D3 Wording standard (all three kinds of text, EN + VI): everyday words; say what a thing is for before how to fill
  it; explain every payroll word the moment it appears; an example with real-looking names, dates and amounts;
  name the common mistake and what happens; a sentence may be long if it carries one idea; never trim meaning to
  save room; Vietnamese written with the same care, not word for word.
- D4 Tone: **B, "simpler still"** — chosen by the owner 2026-12-06 from `docs/design/plain-wording-sample.html`
  (A = first proposal, B = simpler). B is the standard for ALL text: every payroll word explained the moment it
  appears, everyday words ("the people who check payroll", "thrown away", "group of staff"), one idea per sentence,
  spoken to "you", comparisons where they help, round numbers in examples, nothing cut to save room. Exemplars:
  `docs/handovers/plainwords/sample_text.json` (`.B` entries: 21 fields, lesson L2, two answers).
- D5 Build mode: phased, in this session.
- Standing: white-label (below), design mandate, Lucide icons, no emoji, no gradients, `#5A4BB0` primary, concise
  CHROME (buttons, labels) — the help TEXT itself is exempt from concision by D3.

## White-label rule (binding)
The word "Odoo" must never appear in anything a user can see (labels, tooltips, help text, examples, placeholders,
empty states, toasts, translations). Technical identifiers, comments, logs and these docs are exempt.

## Design bar (binding; score 1–5 in every report)
"extreme WOW, intuitive, out-of-this-world experience, best in class": a hero moment (point at a label and a calm
card answers "what is this?" with an example, in under half a second); zero dead-ends (no empty box, every missing
part simply absent); plain language; motion with purpose; measured against the best consumer products.

## Facts (verified 2026-12-06)
- Field help exists for 92 fields on 14 screens, one `<module>/learn_manifest.py` per screen (EN + VI; keys
  `how` / `filled_by` / `if_changed` / `used_by` / `values` / `choices_when`). No meaning / example / mistake yet.
- Forms such as Add employee have NO manifest fields: new writing (P3).
- 50 lessons / 416 steps and 89 ready-made answers live in `docs/tutorial_poc/author/data.js` (generated into
  `pb_learn/static/content/learn_content.json`).

## Phases
| Phase | What | State |
|---|---|---|
| P1 | Hover card, example line, pin, "show all help"; new content keys end to end; the 21 sample fields | handover 2026-12-06 |
| P2a | Field text for the other 11 screens (71 fields), EN + VI, tone B — data only, branch `plainwords-text` | handover 2026-12-06 |
| P2b | Lessons (50 / 416 steps) and answers (89) in tone B with examples, incl. the renderer support; PayAI live-answer style | after P1 lands |
| P3 | Field help for forms that have none (Add employee, Workforce setup, Leave policies) | later |
| Ship | Fable, after each phase | |

Ledger: `PLAINWORDS_LEDGER.md` (starts at W1; `docs/handovers/payaicalm/PAYAICALM_LEDGER.md` C1–C23 still bind).
