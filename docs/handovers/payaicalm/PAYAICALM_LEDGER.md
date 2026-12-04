# PAYAI CALM — conventions and gotcha ledger

Read before coding. Add a row (next number) whenever you hit a new trap. Earlier ledgers that still bind this code:
`docs/handovers/learnrev/LEARNREV_LEDGER.md` (LR rows), `docs/handovers/onechat/ONECHAT_LEDGER.md`,
`docs/handovers/payai/PAYAI_LEDGER.md` (PA rows).

| # | Date | Trap / fact | Rule |
|---|---|---|---|
| C1 | 2026-12-05 | **OWL markup flicker**: `t-out` of a NEW `markup()` object re-inserts the DOM on every render — scroll position, an open `<details>`, and focus in an input are lost. | Anything drawn with `t-out` that holds state the person can touch (the Fields find box, expanded field) must return the SAME Markup object while its HTML is unchanged — use `CoachHost._stable(slot, html)` (coach.js ~1988) with a per-turn slot. |
| C2 | 2026-12-05 | Controls in the drawer are handled by ONE delegated click handler on the root (`onClick`, coach.js ~3273) keyed by `data-act`. A direct `t-on-click` in the header once did not fire and cost three rounds (comment at coach.xml 62–66). | Every new control = a declared `data-act="c-…"` handled in `onClick`. No per-element handlers in HTML strings. |
| C3 | 2026-12-05 | The chat (`AiInsightChatEmbedded`, pb_payroll_ai_insights) draws the stream and the composer; the drawer hands it renderers through the `helper` object (`_makeHelper`, coach.js ~1012). People without the PayAI group get the drawer's own fallback stream (`bodyHTML`, coach.xml 126–138). | Every new turn kind must render through `_turnHTML` so BOTH streams get it. Test both. |
| C4 | 2026-12-05 | The Guide switch (`pb_learn.guide_enabled`) is OFF by default; `guideOn`/`guideShown` (coach.js ~1851) gate everything Guide-shaped. | Every change must be correct with the Guide ON and OFF. |
| C5 | 2026-12-05 | No local server install. Python tests and browser walks run on the server against a clone (PA10, PA37, PA38, PA50, LR17, LR26). Clone DBs are reachable from the internet. | Stage from `git archive HEAD` + overlay only this phase's modules; AI connection OFF on the clone before tests (LR17); never leave a clone login or walk server running; make your OWN throwaway clone (LR26) and drop it + its filestore after; never touch `/odoo/odoo-server/addons`, port 8069, or the served databases (`payobook`, `payobook_template`, `p0clone`, `rize`, and any other tenant). |
| C6 | 2026-12-05 | The Learn content generator can wipe `pb_learn` `vi_VN.po`; a PO entry needs three things to load (see LR ledger + `docs/handovers/learnrev/tools/vi_overwrite_guard.py`). | Run the guard after any regeneration; restore the .po if it shrank. |
| C7 | 2026-12-05 | Other sessions commit to `19.1` in the same modules (e.g. `3bcebfacc` touched PayAI charts on 2026-12-05). | Work only in this worktree; explicit paths in `git add`; never `git add -A`; no manifest version bumps (Fable bumps in the ship commit); no push. |
| C8 | 2026-12-05 | PayAI must never offer a door into Settings › Access and delegations (`isAccessTarget` / `dropAccess`, guide_panel.js 57–83). | Any new renderer that draws path / before / next chips or doors must go through the same filter; test it. |
