# SETTINGSFLOW — ledger (rulings and gotchas)

Every SETTINGSFLOW handover references this file. Append; never rewrite. IDs are stable.
Also binding: `docs/design/GUIDED_STUDIO_STANDARD.md` (P2 onwards) and the SHELLMOVE ledger
(`docs/handovers/shellmove/SHELLMOVE_LEDGER.md`) wherever the shared shell `pb_guided_studio` is used.

## 1. Rulings

| ID | Ruling | Source |
|---|---|---|
| SF-R1 | One home per setting. A card listed for a menu's Settings page is never drawn by the main Settings, as long as that menu's screen is installed in this database. If the menu is not installed, the card stays in the main Settings (it must never vanish from everywhere). | owner 2026-12-06 + architect |
| SF-R2 | The list of which menu owns what lives in ONE file (`pb_settings/static/src/js/settings_homes.js`); the main Settings and the menu Settings pages both read it. Never keep a second copy. | architect P1 |
| SF-R3 | Retired cards (Salary structures, Payroll settings, Approvals inbox, Survey action plans) are removed from the Settings descriptors only. Their screens, actions, menus, records and server-side guards stay exactly as they are. | owner 2026-12-06 |
| SF-R4 | Never "Odoo" in any user-visible string (labels, help, toasts, lesson text, `.po` msgstr). Technical identifiers keep their real names. | owner, standing |
| SF-R5 | Plain words on screen: the screen's own names ("Home › Settings"), no codes. Few words: a card or step = a title + one line. | owner, standing |
| SF-R6 | A help lesson or ⌘K row that names the old place of a moved card is updated in the same phase (a screen change updates its lessons). | owner standing rule 2026-10-12 |

## 2. Gotchas

| ID | Gotcha | Source |
|---|---|---|
| SF1 | `zsh` expands `--include=*.js` itself: quote it (`--include='*.js'`) or grep finds nothing and says "no matches found". | architect P1 |
| SF2 | The main checkout `/Users/adity/Documents/GitHub/gitlocal` is ~124 commits behind `origin/19.1`. Work only in the worktree `gitlocal-worktrees/settingsflow` (branch `settingsflow`, cut from origin/19.1 at 024d2491a). | architect P1 |
| SF3 | Native settings cards (`nativeSection`, from `pb_settings/static/src/js/native_settings.js`) carry no `xmlid` and no `tag`: their presence is `viewXmlids.some(id => present[id])` and they open `res.config.settings` with `context.pb_settings_section`. `WorkspaceSettings` handled neither before P1. | architect P1 |
| SF4 | Ask HR's queue is a HOME lens (`pb_ask_hr/static/src/js/askhr_lens.js:547`, `HOME_LENSES`), not People. | architect P1 |
| SF5 | A local server keeps serving the OLD asset bundle after a JS file changes (the bundle's file list/version is cached in the running process). After any JS edit: `DELETE FROM ir_attachment WHERE url LIKE '/web/assets/%'` on the walk database AND restart the server, then check the new code is loaded (`odoo.loader.modules.get("@pb_settings/js/settings_hub")…toString().includes(…)`). | P1 walk |
| SF6 | CDP `Runtime.enable` / `Log.enable` REPLAY the console messages the page already had, so a walk that reuses a tab reports the previous page's errors as its own. Open a fresh target per walk script and close the old ones. Local copies also log a 500 for `web_tour.interactive` and a SharedWorker warning until `/web/assets/%` attachments are deleted (no filestore, SM17): environment noise, not a finding. | P1 walk |
| SF7 | `pb_settings_hub._resolve` used to send a reader whose remembered category had gone (e.g. `pbst.cat.v1 = "hiring"`) to the group of the FIRST CATEGORY in the array (Formula Engine → Payroll), not the first group. P1 makes a remembered category that is no longer listed say nothing about the group, so the page opens on the first group (Company). | P1 walk |
| SF8 | Learn lessons and screen-guide text are GENERATED: edit `docs/tutorial_poc/author/data.js`, run `python3 docs/tutorial_poc/author/tools/gen_learn_data.py` then `--check`, commit `pb_learn/static/content/learn_content.json` and bump `pb_learn`. PLAINWORDS (Codex) rewrites the English of the same file with `apply_english.py`, which refuses a stale `old` — a place-name change made here shows up there as a refusal, not a silent overwrite. PayAI's own product facts are a separate copy in `pb_payroll_ai_insights/models/payroll_ai_engine.py` (`ONBOARDING_SYSTEM_PROMPT`): a moved card must be updated there too. | P1 |
| SF9 | The local reference DB `lf_base_20261201` does not have `pb_voice` (nor `pb_review_forms`, `pb_tenants`) installed. P1 built `sf_base` = copy + `-i pb_voice`; copies of it (`createdb -T sf_base …`) carry the suites and the walks. Talent › Settings shows no Review forms locally for that reason. | P1 |
| SF10 | Three ⌘K rows still say only "Settings" as their place: Approval Matrix (correct: main Settings), Bank layouts (`pb_pay_delivery`, now Payroll › Settings) and Kinds of leave (`pb_leave_setup`, now Workforce › Settings). Not wrong, but vague; left for P2 to avoid two more module releases. A menu's Settings page opened from a HubShell names its way back "Back to Workspace settings" (the lens `title`), Workforce's says "Back to Workforce". | P1 |
| SF11 | Codex (PLAINWORDS) pushes and releases `pb_learn` / `pb_payroll_ai_insights` every 20–40 minutes. A rebase conflicts on `learn_content.json` every time: take upstream's file, rerun `gen_learn_data.py` and `--check`, and bump `pb_learn` above upstream's. Codex's release script ships every module whose files differ from the server, so an unreleased SETTINGSFLOW commit on `19.1` can go live inside Codex's release (P1 did: `815c15802`). Before releasing, read `/opt/deploy-notes.md`; if a LATER commit already shipped your modules, verify instead of re-releasing — re-releasing an older commit would copy older `pb_learn` files over newer ones. | P1 release |
