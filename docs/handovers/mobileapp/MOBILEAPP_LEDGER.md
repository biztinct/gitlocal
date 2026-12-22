# MOBILEAPP ledger: binding rules, traps, run log

## Rules (every worker)
- R1 Never write the word "Odoo" (or any Odoo branding) in anything a user can see: labels, help, errors, toasts,
  placeholders, `string=`, `help=`, `.po` msgstr. Technical identifiers (`from odoo import`, module names) stay as they are.
- R2 User-facing words are very easy English: short sentences, familiar words, the words already on the screens.
  No technical terms, no customer names, no project notes in the product.
- R3 Shared screens work for every tenant. Nothing hard-coded for one company.
- R4 Reuse the Payobook look: Inter, the `--pbim-*` tokens, `pb_me_portal.ess_icon` icons. No new colours or fonts.
- R5 Contrast 4.5:1 for normal text, 3:1 for large text; visible keyboard focus; touch targets at least 44px.
- R6 Desktop (768px and wider) must look exactly as before unless the brief says otherwise.
- R7 Workers do not commit, push, deploy or start other agents. Do not touch files outside the brief's scope.
  Never edit vendored standard addons (`web`, `portal`, `website`, `hr*`, ...).
- R8 Every asset or view change bumps that module's manifest version (and any test that pins it).
- R9 New strings get entries in the module's existing `.po` files (vi_VN, id_ID) following docs/LOADING_LANGUAGE.md.
- R10 A page must never 500 because of the shell: wrap optional lookups, fall back to today's page.
- R11 No passwords, keys or customer data in code, tests, briefs or reports.
- R12 Report in 300 words or fewer: what changed (files), what was run, result, anything open. Long output goes in a file.

## Traps
- T1 A global function named `top` breaks a classic script (`window.top`). Found in the mock-up.
- T2 `me_home.js` moves tile DOM nodes; cloning them breaks stock counters.
- T3 pb_me_team and pb_huddle depend on pb_me_portal. pb_me_portal must not depend on them: use `self.optional(...)`.
- T4 `/my/training` already has its own manifest (pb_training). Plan the scope overlap in P2.

## Run log
| When (Sydney) | Task | Who | Model, effort | Checked | Notes |
|---|---|---|---|---|---|
| 22 Dec 11:10 | First look at portal and Huddle | finder | Haiku 5.5 low | read by orchestrator | |
| 22 Dec 11:31 | Mock-up `docs/design/mobile-app-poc.html` | orchestrator | Fable 5.2 | Chrome desktop + 390px, no console errors | owner approved 11:52 |
| 22 Dec 11:53 | Facts: portal shell; Huddle app and push | 2 finders | Sonnet 5.5 medium | key items re-read by orchestrator | saved as FACTS files |
