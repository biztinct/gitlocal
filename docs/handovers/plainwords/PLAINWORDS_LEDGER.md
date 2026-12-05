# PLAINWORDS — conventions and gotcha ledger

Read before coding. Earlier ledgers that bind this code: `docs/handovers/payaicalm/PAYAICALM_LEDGER.md` (C1–C23,
especially C1 stable markup, C2 delegated acts, C5/C12/C14/C15 clone rules, C6/C13 words + vi guard, C7 worktree
rules), `docs/handovers/learnrev/LEARNREV_LEDGER.md` (LR rows: truth gate, manifests).

| # | Date | Trap / fact | Rule |
|---|---|---|---|
| W1 | 2026-12-06 | The (i) and its card are laid at run time by `pb_learn/static/src/coach/field_info.js` (`InfoLayer`, `injectInfo`, `openFieldCard`); no product template imports it. A header is found by `[data-coach=anchor]` + the column's words (EN or VI). | Keep it that way: no edits to product templates for field help. A field with no anchor / no visible header simply gets nothing. |
| W2 | 2026-12-06 | A sortable column header listens for presses on itself. | Hover opens the card; a CLICK on the header's words must still reach the header (sorting keeps working). Only the (i) swallows its own press. |
| W3 | 2026-12-06 | Manifest text is checked by the truth gate (`pb_learn/tests/guide_truth.py`): every sentence EN + VI, refs resolve. | New keys follow the same rule: present ⇒ both languages. Examples must describe what the screen really does. |
