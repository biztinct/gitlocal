# PLAINWORDS — P2b handover: lessons and answers get an Example, and the first rewrites

Read first: `PLAINWORDS_PROGRAM.md` (D3 wording standard, D4 tone B — decided), `PLAINWORDS_LEDGER.md`,
`sample_text.json` (`lesson_L2[].B` and `answers.*.B` are the register and, for lesson L2 and the two answers, the
approved text), `P1_REPORT.md` (how tests / the clone walk are run). Open `docs/design/plain-wording-sample.html`
("A full lesson", "Two answers" tabs — column B is what the owner chose).

Worktree: `gitlocal-worktrees/plainwords-text` (branch `plainwords-text`, now equal to `plainwords` at
`cb238e132`). ANOTHER AGENT is working in `gitlocal-worktrees/plainwords` (P1b: label targets) — never touch that
worktree; avoid its files where you can: `pb_learn/static/src/coach/field_info.js`, every `*/learn_manifest.py`,
the `_onKey` part of coach.js. You both regenerate `pb_learn/static/content/learn_content.json`; that is expected
(Fable regenerates after merging).

**White-label rule (binding):** "Odoo" never appears in anything a user can see.

## Owner rulings that shape this phase
- Tone B everywhere; never shorten an explanation to save room; an example wherever possible.
- **English only.** Vietnamese is translated later by Codex from a handover Fable writes. Do NOT write or touch
  Vietnamese here. The owner said not to worry about what Vietnamese users see meanwhile: a rewritten line keeps
  its OLD `vi` string untouched in its `B(en, vi)` pair (stale, replaced by Codex); a NEW line (`eg`) has English
  only and Vietnamese users see the English until Codex translates.

## 1. Verified plumbing (±10 lines)
- Lesson and answer text: `docs/tutorial_poc/author/data.js` — 50 lessons (`id: "L…", station: …`, `steps[]` with
  `kicker`, `title`, `look`, `means`, `affects`, `press`, `tip`, `consequence`, optional `variants` per country,
  optional `field: "<screen>.<key>"`), quiz (`question`, options with `text` / `explanation`), 89 answers
  (`id`, `label`, `match`, `showMe`, `blocks[]` with `k: "p" | "steps" | "warn" | "src"`), scenarios (`say`).
  `B(en, vi)` makes the pair.
- Generator `docs/tutorial_poc/author/tools/gen_learn_data.py`: `STEP_LINES` 679, `VARIANT_FIELDS` 682,
  `fill_field_steps` 720–765 (a FIELD step never authors `means` / `affects`: they are written from the manifest
  field — today `_first(help | how | filled_by)` = first sentence only — plus `uses`), `_shape_problems` 772
  (a step with `look` must have `means` and `affects`; `press` needs a real anchor), the language gate, `--check`.
  Manifests reach it through `tools/export_manifests.py`.
- Players: `pb_learn/static/src/coach/lesson_panel.js` (`LINES` 32, `VARIANT_FIELDS` 40, `line(...)` ~113–160 —
  the drawer's lesson card); find every other surface that draws a step's lines or an answer's blocks (the Learn
  journey / station pages under `pb_learn/static/src/`, the walkthrough bubble that draws a scenario's `say`,
  `coach.js` `_answerHTML` for answer blocks) — grep `means`, `affects`, `blocks`, `k === "warn"`.
- PayAI's typed-question answers: the system prompt lives in `pb_payroll_ai_insights` (see
  `tests/test_onechat_prompt.py`, `tests/test_prompt_branding.py` for where it is built and what is pinned).

## 2. What to build
S1 **An Example line on a lesson step.** New optional step key `eg` (`B(en)` — allow a pair with only English;
decide the cleanest spelling, e.g. `B("…")` with one argument, and make the generator and the language gate accept
a missing `vi` for `eg` ONLY). Allowed inside `variants` too. Every surface that draws a step draws the example
after "It affects" as the amber Example box (same look as the field card's: `.lrn-eg` — reuse P1's styles, do not
fork them). Absent ⇒ nothing drawn.
S2 **Field steps speak tone B by themselves.** `fill_field_steps`: when the manifest field has `plain`, `means` =
the FIRST PARAGRAPH of `plain` (whole paragraph, not the first sentence) and `eg` = the field's `example`;
otherwise today's behaviour. `uses` / `affects` unchanged. (All 99 fields have `plain` now.)
S3 **An Example block in an answer.** New block kind `{ k: "eg", v: B(en) }`, drawn as the same amber box, placed
by the author (normally after the `p` and before `steps`). Generator + every answer renderer + both streams of the
helper (PAYAI CALM C3).
S4 **Rewrite, English, tone B — the first set** (proves the mechanics and sets the pattern for the writers that
follow):
- Lesson L2 (payruns): the 10 steps from `sample_text.json` `lesson_L2[].B` — split each `text` across the step's
  own lines (`look` = what to look at, `means`, `affects`; keep `press` / `tip` / `consequence` where the step has
  them, reworded in tone B) and put `example` in `eg`. Rewrite its quiz question, options and explanations too.
- Answers `whoapproves` and `stuckwaiting` from `answers.*.B` (`p` blocks, the `eg` block, `steps` and `warn`
  reworded in tone B; `showMe` anchors and `src` untouched).
- Every other lesson of the `payruns` and `runpayroll` stations and every answer whose `screens` include `payruns`
  or `runpayroll` — written by you to the same standard. Truth first: read the screen's code / manifest before
  writing; examples with correct sums, late-2026 dates, Vietnamese given names, "Payobook Logistics"-style
  companies, never a real customer, never "RIZE". Titles and kickers may be reworded where they are jargon.
  Country `variants` keep their facts; reword them in tone B.
S5 **PayAI answers typed questions in the same style.** Add to the assistant's standing instructions (where the
tone / language rules already sit): answer for someone who has never run payroll; explain each payroll word the
first time it is used; give one short worked example when it helps; say what to press next. Must not weaken any
existing rule (redaction, command safety, no Settings › Access door, white-label, answer language). Update the
prompt tests that pin the text.
S6 **A translation export for Codex.** `docs/handovers/plainwords/tools/export_for_translation.py`: walks data.js
(through the generator's own parser) and the manifests, and writes `docs/handovers/plainwords/to_translate.json`:
every user-facing text whose English changed since `origin/19.1` or that has no Vietnamese — `{id, where, en,
old_vi}` — plus a counterpart `apply_translation.py` that takes `{id, vi}` rows and writes them back into the
`B(en, vi)` pairs / manifest dicts, refusing a row whose `en` no longer matches. Tests for both (round trip).

## 3. Non-goals
No Vietnamese. No other stations' lessons or answers (the writers after you do them). No change to the card, the
hover, the pin, PayAI's layout or abilities. No manifest edits beyond what S2 needs to read. No version bumps,
push, deploy, rebase.

## 4. Tests (new ones must fail on the old code)
- T1 generator: `eg` accepted with English only; refused with empty English; `--check` clean; the language gate
  still requires `vi` for every other key.
- T2 field steps: `means` = first paragraph of `plain`, `eg` = `example`; a field without `plain` behaves as
  before; an authored `means` on a field step is still refused.
- T3 every step surface and every answer surface draws the Example box when present, nothing when absent, escaped;
  both helper streams.
- T4 lesson L2 and the two answers carry the approved text (spot pins on distinctive sentences).
- T5 prompt tests: the new style lines present; every older pinned rule still present.
- T6 export / apply round trip; a stale `en` is refused.
- T7 all older suites unchanged or changed with a listed reason; the Learn truth gate and anchors check at their
  base numbers (12 / 10) or better; clone run vs base: 0 new failures.
Browser walk (own throwaway clone): play lesson L2 in the drawer start to finish (Example box on each step, the
spotlight still lands, the quiz reads well); the same lesson on the Learn page; ask "Who approves this pay run?"
and "Why is my run stuck waiting?" (Example box, Show me buttons still work) with and without the PayAI group; a
field step shows the field's plain first paragraph + example; 390 px; console clean. Clean up and verify.

## 5. Report
`docs/handovers/plainwords/P2B_REPORT.md`: scope table, deviations with reasons, tests before / after, walk table,
the list of lessons / answers rewritten (ids), anything in the old text you found wrong about the screen, counts
left for the writers (lessons / steps / answers per station), `to_translate.json` row count, changed modules, new
ledger rows (use W30+ to avoid clashing with the other agent's W13+). Commits per feature, explicit paths, ending
with `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`.
