# OPENROLE ledger — binding rules, rulings, gotchas

Read with `OPENROLE_PROGRAM.md` (decisions OD1–OD4, rulings DR1–DR8) and
`OPENROLE_FACTS.md`. Add a row here whenever a new gotcha is hit (`OR<n>`).

## Binding rules (every phase)

| # | Rule |
|---|---|
| R1 | **White label.** The word "Odoo" never appears in anything a user can see or receive: labels, help, toasts, errors, field `string=`/`help=`, selection labels, mails, `.po` msgstr. Technical identifiers, comments, logs, docs keep the real name. Fix any you touch. |
| R2 | **Plain words, screen words.** One decision per step; title + ONE line (≈8 words). No jargon (requisition, record, state, preset, family, sync, config). Words: role, hiring request, sign-off, hiring manager, recruiter, talent lead, stage, template, advert, application form. |
| R3 | **Guided Studio standard** `docs/design/GUIDED_STUDIO_STANDARD.md` is binding (FACTS §12.C.1 lists GS-1…28). Use the shell `pb_guided_studio`; never copy it; **never restyle a `pbgs-` class** from a screen stylesheet. Own prefix `pbor-` (grep it free first). Section-10 checklist goes in every report. |
| R4 | **Design bar.** Indigo `#5A4BB0` through the shell tokens, Lucide icons via `gsIcon()`/`ic()` (name must exist in `pb_import_kit/static/src/js/import_icons.js` — an unknown name silently draws a tick), no emoji, no gradients, ONE solid primary per bar. Light AND dark. |
| R5 | **Languages.** Every new user-visible string gets `vi_VN` and `id_ID` entries in `pb_hiring/i18n/*.po`, each with the three comment lines (`#. module: pb_hiring`, `#. odoo-javascript` or `#. odoo-python`, `#: code:addons/pb_hiring/<path>:0`). Append as text; never `polib.save()`. Template literals inside attribute expressions are NOT extracted — use `_t` getters. |
| R6 | **Server gates in the facade.** Model button methods carry no group checks (FACTS §16.2-11). Every public facade method starts with its gate and raises `AccessError` with a plain sentence. Never use a context key as a permission (RF1). No `sudo()` except named, commented reads. |
| R7 | **`state` and `request_state` are never written directly.** Use `_open_for_candidates()`, `_request_write()`, `_request_send_in()`, `_ask()` (FACTS §1.5, §16.2-10). |
| R8 | **Money.** No field-level `groups` on budget fields; never add two currencies; no conversion (FACTS §9.2). |
| R9 | **Data safety.** Nothing created or changed on `rize` or `sudima` by hand. Never delete payobook demo data. Demo/test records are prefixed `DEMO`, never contain "RIZE". No customer data, spreadsheets, PDFs, `RIZE/`, `outputs/` or secrets in a commit (the repo is public). |
| R10 | **Git.** Work in the worktree, branch `openrole`. One feature = one commit, explicit `git add <paths>` (never `-A`). Before release: `git fetch && git rebase origin/19.1`, re-test, `git push origin HEAD:19.1` (never force). Commit messages end with `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`. |
| R11 | **Release.** Only `tools/release.sh <tier> <modules> [upgrade]` from the worktree; read `/opt/deploy-notes.md` on the server and `docs/deploy/PENDING.md` first; Sydney window Mon–Fri 1:00 am–12:59 pm and all weekend, otherwise STOP and report. Five databases (payobook, payobook_template, p0clone, rize, sudima). **Never abm.** One addons directory. Combined-release rule: take every PENDING row marked ready with no hold in the same run; leave rows that wait for the owner's word. Stored fields → tier `risky`. Update PENDING.md after (row → Released) and push it. |
| R12 | **Testing.** Local Mac copy first (`~/odoo19`, a throw-away copy of a base DB — recipe in `docs/handovers/leavepolicy/LEAVEPOLICY_REPORT.md:220-228` and the newest GROUPINGS report). Stored fields / assets → also a final check on your OWN named clone service on the server (own port, own DB, own module copy, crons + mail off, dropped afterwards — every DB on that box is internet-reachable). Never stop/start the shared service for a test. `--http-port=<free>`, never `--no-http`. Tag syntax: bare tag (`openrole_p1`), not `/pb_hiring:tag` (runs nothing, exits 0) — read "of N tests". Known baseline: ~25 failures + 3–5 errors pre-exist in the pb_hiring suite; compare old vs new on the SAME copy. |
| R13 | **Browser walk is mandatory.** Every step, console open, light + dark, 1440 / 1180 / 820 / 390 wide, keyboard (Alt+↓/↑, Ctrl+Enter, Tab order), en + vi + id, as recruiter AND talent lead. If the DevTools Chrome is locked by another session do not kill it — use the Claude-in-Chrome tools or headless. Delete screenshots after. |
| R14 | **Additive only outside `pb_hiring`.** Shell changes must be new props/slots whose default leaves every screen unchanged (SF-R9). Do not import from `pb_new_hire`, `pb_hiring_internal`, `pb_plan_hiring`, `pb_org_structure` (they depend on `pb_hiring`): probe `'field' in Model._fields`. |
| R15 | **Anchors.** `data-coach="hi-raise"` and `hi-wizard` must stay in `hiring_board.xml`, `hi-askform` in `hiring_requests_p3.xml` (pb_learn lint, FACTS §14) until P6 changes the registry in the same commit. |
| R16 | **New files join the gates.** Add each new xml/js file to the source gates that list files by name (`tests/test_hiring.py:549-621`), add it to the manifest assets, bump the version. |

## Gotchas inherited (read the cited section before coding)

FACTS §12.C (shell + Leave policies ledger: LP11–LP31, S123, G-1…G-6), §15.5
(RFIT/RECRUIT: RF1, RF13, RF20, RF27, RF28, RF31, RC13, RC19, RC32, RC65, RC98),
§16.2 (21 things that bite).

Most likely to bite in P1:

- G-1 `useGuidedStudio` must be called in the client-action root.
- G-3 a new unsaved role must set `studio.state.saved = "unsaved"`.
- G-4 no built-in primary on the last step — the final button lives in the step body.
- G-5 refusal `step` is the step **key** in this programme (not a number).
- LP12 no new `markup()` per render; no `t-as` named `lt/gt/and/or`; no JS globals
  (`String`, `Number`, `JSON`, `parseInt`) in templates (RC65).
- LP13/SF14 bare Sass `min()`/`max()` breaks the WHOLE asset bundle.
- LP16 a wrong service name or template global blanks the web client with no
  server error — walk the screen after every asset change.
- RF27 never a local named `user`/`uid`/`context` in a function that calls `_()`.
- RC13 any act_window dict handed to `doAction` carries `'views': [[False,'form']]`.
- RF28 role notices are told once (`pb_told`); a new door must not re-notify.
- `pb_org_structure` refuses `create` while hiring is paused for the team/job —
  show its sentence on step 1, do not swallow it.

## New gotchas (this programme)

| Id | Phase | Gotcha |
|---|---|---|
| OR1 | P1 | **The shell has no dark palette.** `.pbgs-choice` is `background: white` by rule and `GsExample` paints `--pbgs-p-dark` (= `--pbim-primary-dark`), which the Hiring dark tokens (`pbhr-dark-tokens`) turn LIGHT — so putting the Hiring dark tokens on a shell screen gives white tiles with light text and a pale "Try it" card. The studio therefore stays on the light palette under an OS dark preference (like every other guided screen); the board and role page around it keep their dark theme. A dark studio needs a token-only change in `pb_guided_studio` (tiles on `--pbgs-card`, an explicit dark example colour), not screen CSS. |
| OR2 | P1 | **A locked step is refused before `onLeaveStep`.** `studio.go()` returns early for a locked key, so on a brand-new record "Save and continue" / Ctrl+Enter / Alt+↓ do NOTHING unless the screen's `primary()` saves step 1 itself first (`if (!this.id && !await this.leaveStep()) return;`, Leave policies does the same). |
| OR3 | P1 | **Local asset bundle is stale after a JS/XML edit** on a running local server: delete `/web/assets/%` attachments and restart (or the walk tests old code). Minified bundles drop comments — grep for code, not a comment, when checking which build is served. |
| OR4 | P1 | **Walk language = `res.users.lang` written the way the product's language switcher does** (`pb_theme/static/src/js/language_switcher.js`: write `lang`, reload). On the local copy users created with `lang: vi_VN` came back `en_US` after the first login, so the page stayed English while the catalogue was fine. Check `/web/session/get_session_info` → `user_context.lang` before judging a translation. |
| OR5 | P1 | **`.po` msgids that already exist with only `#. odoo-python` never reach the browser.** Before appending, look the msgid up: if it exists, ADD `#. odoo-javascript` + a `#: code:` line to that block (and keep its msgstr) instead of appending a duplicate. Model strings (field labels, selection labels, action names) need their `#: model:` line on the SAME block as the code use. |
| OR6 | P1 | **A to-do's "assigned to you" email** goes out from `mail.activity.create` whenever the assignee is not the current user; `with_context(mail_activity_quick_update=True)` keeps it quiet. Used for the talent-lead confirmation to-do while hiring emails (`pb_hiring.notify_mail`) are off. |
| OR7 | P1 | **The DevTools Chrome profile is often locked by another session.** Headless Chrome through `playwright-core` (copied into the scratchpad) with `executablePath` = the system Google Chrome works for the walk, isolated per run, no profile clash. |
| OR8 | P1 | **`ops/claude_clone.sh` copies p0clone only** (fixed rail). p0clone has no hiring users: the walk on the clone uses `admin` with a password written straight into the clone (a pbkdf2 hash via passlib) — setting `password` from an `odoo-bin shell` on the clone did not take. |
| OR9 | P2 | **A role being set up has no stage history.** `_avg_days` is keyed by the role's job, and a studio draft gets its job only when it is opened, so "typical days" on step 4 were always empty. The journey card reads the board's own sums over the company's stage log (`_avg_days(..., domain=[('company_id','=',…)])`) until the role has history of its own. |
| OR10 | P2 | **`preset_save` edit used to write `stage_ids` on every call.** A rename-only call (`{id, name}`) would have emptied a template. It now writes stages only when `stage_ids` is in the payload; the matrix toggle always sends them. |
| OR11 | P2 | **P1's static test pinned the manifest version** (`== '19.0.2.32.0'`), so any later bump fails it. Changed to "at least"; later phases pin their own version in their own static test. |
| OR12 | P2 | **`seed_journey` runs on every module load (data file), before post-migrations.** The 2.33.0 migration therefore logs "0 starter templates made" — the data file already laid them. Check the rows, not the migration's log line. In SQL, a preset made by code has `is_standard` NULL, not false: count with `coalesce(is_standard, false) = false`. |
| OR13 | P2 | **Local copies made with `createdb -T` have no filestore.** The walk console then shows 500s for the website logo, the favicon and `/bus/websocket_worker_bundle` (an attachment file that is not there). Environment only — filter them, or copy the filestore like P1's runner did. |
| OR14 | P2 | **`ops/claude_clone.sh status` = "inactive" does not mean the clone is free.** The service is stopped for the whole of somebody's `up`. Read `/opt/deploy-notes.md` for an open `claude_clone up` START first: P2's `up` (08:28 UTC) collided with LEAVESETUP's (08:26) and stopped theirs. |
| OR15 | P3 | **Selection labels reach a studio screen through the server (`_description_selection`), i.e. the DB translations of `ir.model.fields.selection`** — a `.po` block needs its `#: model:ir.model.fields.selection,name:pb_hiring.selection__<model>__<field>__<value>` line, not only a `code:` line. `id_ID.po` never had the interview's own format labels ("In person" …), so Indonesian showed them in English; P3 added them with all three selection lines (interview, step, template round). |
| OR16 | P3 | **`_panel_people` stops at 600 employees** (the board's schedule sheet list, `limit=600`). On a large company an interviewer past the first 600 has no name in the sheet (`panelName` looks only there). P3 gave `_panel_people` an optional `limit` (studio search 5,000) and the pre-fill reply carries `panel_people` rows that the sheet merges in; typing a name in the sheet itself is still capped (owner question). |
| OR17 | P3 | **Walk recipes for the board:** `/odoo/action-pb_hiring.action_pb_hiring_hub?pb_role_id=N` does NOT open a role (the id travels in the action's context) — search the role and click its title; a candidate card's quick buttons appear on hover only — click the card (`.pbhr-kc`) to open the drawer; the drawer's scrim (`.pbhr-cscrim`) blocks the role tabs until Escape. A title that contains a step's name ("DEMO Clone Interviews") makes `rail button hasText 'Interviews'` hit step 1 — keep walk titles free of step words. |
| OR18 | P3 | **Snapshotting the new code on a Mac:** bsdtar has no `--skip-old-files`; `git archive HEAD | tar -x` FIRST, then overlay `git ls-files -m -o` — the other way round silently gives an addons dir with only the changed files (the run dies at load). Also: the clone's `admin` is archived on p0clone — make it active on the clone (and write the pbkdf2 hash through stdin: inside `ssh "…"` the `$` signs of the hash are expanded by the remote shell). |
| OR19 | P3 | **OWL `t-model` and `t-on-change` on the same select both fire, order not promised.** The schedule sheet's stage select keeps its `t-model` and the handler reads `ev.target.value` itself before asking for the round's settings. |
| OR20 | P4 | **Escape never reaches the shell's in-page question (`studio.confirm`).** The web client's hotkey service handles Escape first (a registered "escape" hotkey) and calls `stopImmediatePropagation()`, so the shell's `window` keydown listener (bubble phase) never sees it. The question closes only with its two buttons — true for the P2 template question, P3's plan question and P4's advert/form questions alike. The fix belongs in `pb_guided_studio` (listen in the capture phase, or register through `useHotkey`), not in a screen. Odoo's own dialogs (the advert's edit dialog) do close on Escape. |
| OR21 | P4 | **"Written" means words, not html.** An emptied rich-text box keeps `<p><br></p>`, which `(body or '').strip()` counts as text — `_ensure_advert` (Publish) would make such an advert final. The studio's checks use `is_html_empty` + `html2plaintext` (`_advert_text`); the words count is `len(text.split())`. Publish's own test is unchanged (non-goal). |
| OR22 | P4 | **At Open the advert is made final BEFORE `_open_for_candidates()`.** `_ensure_job` copies `jd_current_id.body` into the job's website description only if the advert is already in use, and `_become_current` → `_open_referrals` does nothing while the role is in `setup`; so referrals open once, inside `_on_opened`, with the rest of the opening (and colleagues are emailed only when `pb_hiring.referral_announce` is on — the Check step's "When you open it" says which). |
| OR23 | P4 | **A facade may hand the screen an act_window nested in its reply** (`{'ok': True, 'action': {...}}`) — the views gate (`test_every_hand_built_window_action_carries_views`) still finds the dict literal and its `views`. The dialog's form is a PRIMARY view with priority 200 opened by xml id, so it is never the advert's default form (`get_views` returns the old one). |
| OR24 | P4 | **Walk titles must avoid every step word** (extends OR17): "DEMO … Advert" made `rail button hasText 'Advert'` hit step 1. Use words like "Seat" or "Lead". |

## Phase log

| Phase | Date | Version | Commit | Released | Notes |
|---|---|---|---|---|---|
| P1 | 2026-12-12 | pb_hiring 19.0.2.32.0 | `3f2a7b8b3`, `f3ee9db55`, `2a5e895f0` | ×5, 6:50 pm Sydney, `pbrel-20261212-074728-74641` OK | studio steps 1–3 + Check and open; 4 sign-off ways; Continue set-up; quick dialog retired; OR1–OR8 |
| P2 | 2026-12-12 | pb_hiring 19.0.2.33.0 | `3113d4020`, `6acf90e96`, `2a5b00033` | ×5, 7:52 pm Sydney, `pbrel-20261212-085228-15332` OK | named stage templates + three starters per company; step 4 Stages; journey card; Open with the usual set-up; set-up add/rename templates; OR9–OR14 |
| P3 | 2026-12-12 | pb_hiring 19.0.2.34.0 | `e6c538ac8`, `5a5846cfa`, `91c184213` | ×5, 9:10 pm Sydney, `pbrel-20261212-100746-59668` OK | step 5 Interviews (people, format, length, scorecard, focus per round); schedule sheet pre-fill; interview plan in templates (+ starters made from now on); Closing… on cancel; OR15–OR19 |
| P4 | 2026-12-12 | pb_hiring 19.0.2.35.0 | `94fb1ae83`, `dfab7d7f4`, `c1760d279` | ×5, 10:25 pm Sydney, `pbrel-20261212-112304-5441` OK (normal) | step 6 Advert (template, page, edit dialog, share, final at Open), step 7 Application form (pick, take out / put back, required, reset, preview); shared advert-words and form-copy helpers; OR20–OR24 |
