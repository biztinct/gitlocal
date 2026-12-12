# SETTINGSFLOW P7b — report ("everything in place", part 2b: choices, embeds and lists with a row panel)

Built from `SETTINGSFLOW_P7_HANDOVER.md` §0, §1, §3 and the P7b parts of §4–§8 in worktree
`gitlocal-worktrees/settingsflow` (branch `settingsflow`). Ledger: `SETTINGSFLOW_LEDGER.md` (new gotchas SF59–SF66).

## 1. Commits on `19.1`

| Commit | What |
|---|---|
| `bdb50bca7` | deployment log: P7b in preparation |
| `fcb7c3547` | SETTINGSFLOW P7b: everything in place, part 2b (+ ledger SF59–SF65) |
| `875b5d432` | deployment log: P7b ready (first release attempt waited out by the server's tidy-up, nothing changed) |
| `444a8d883` | deployment log: the lock wait + ledger SF66 — **released** (module trees = `fcb7c3547`) |
| this commit | this report, deployment log (released) |

`origin/19.1` did not move during the build; pushed fast-forward, nothing rewritten.

## 2. Tests (local, `~/odoo19`, copies of `sf_p7a_base`)

Same command both sides: `-u pb_settings,pb_guided_studio,pb_payroll_ai_insights --test-enable --test-tags
/pb_settings,/pb_guided_studio,/pb_payroll_ai_insights`. Before = `bdb50bca7`'s three modules (`git archive`) in a folder
ahead of the worktree; after = this branch's three modules copied the same way.

| Suite (odoo.tests.stats) | Before | After |
|---|---|---|
| pb_settings | 231 | **259** (`test_settings_p7b`, 13 tests; the counter moves by 28) |
| pb_guided_studio | 13 | **14** (test_33) |
| pb_payroll_ai_insights | 178 | 178 |
| **result line** | 310 run — 3 failed, 3 errors | 325 run — 3 failed, 3 errors after the fix below, **the same 6 names** |

**Failing-name diff: none new, none gone.** The 6 baseline names: pb_guided_studio `test_22` and pb_settings
`TestSettingsHomes.test_t1`, `TestStepWords.test_t4` (frozen-folder artefacts: they walk sibling folders, as in P6/P7a);
pb_payroll_ai_insights `TestEgressSeams.test_04e`, `TestOneSession.test_01`, `TestOneChatConversation.test_1_17`
(no AI provider on the local copy, as in P6). The first after-run also failed my own new `test_t4c` (the client read a
property named `client_secret` from its own argument); renamed, then the suites were run again in the **real layout**
(worktree only, no frozen folders): **325 tests, 1 failed, 2 errors — only the three pb_payroll_ai_insights baseline
names**; every pb_settings and pb_guided_studio test passes.

One earlier test amended (listed, not hidden): `TestInPlaceStatic.test_t10` — the INPLACE count 21 → 36.

| # | Test | Where | Result |
|---|---|---|---|
| T1 | six models, table-driven: a writer writes, a reader without the right gets `has_access('write') = False` (what the page asks) and an AccessError (young worker rule + band, announcement template, journey checklist + step, goal template). Static: each new `LISTS` adapter names its own model (young worker bands also write through their rule, SF60); the class writes only the rule, `ir.attachment`, the template and journey steps; its calls go only to the owning screens' own server halves; no `sudo`, no `unlink` in the client | `test_settings_p7b` T1/T1b | pass |
| T2 | the three panel lists archive with the "On" column (asks first, `action_archive`); young worker bands and journey steps have no `active` → no removal in place; a poster is taken off (`(3, id)`) after a confirm, the file stays; switching support access off asks first | T2 | pass |
| T3 | `'|'` model: announcement templates of another company never show (own + shared do). How claims are paid changes the reader's CURRENT company only (another company of the same user untouched) | T3/T3b | pass |
| T4 | calendar client secret: after a save, neither the save's answer, `provider_configuration` nor `step_facts` holds it; a non-administrator is refused. AI provider key: `settings_connections` never holds it. Static: the client never reads a `client_secret` / `api_key`; the template draws the secret as `type="'secret'" isSet="p.secret_saved"` | T4/T4b/T4c (+ pb_payroll_ai_insights' own test) | pass |
| T5 | How claims are paid: a plain user reads (`can_write: False`) and is refused on save (the pop-up's own AccessError); an expense manager saves; wrong fields / an unknown route / empty refused. Learning: `settings_set` refused for a non-head of training, accepted for the head | T5/T5b | pass |
| T6 | Journey steps saved on their own checklist (the other untouched, `step_count` follows). Templates: `<script>` and `onerror` stripped by the model's own `sanitize=True`, `<b>` kept; a poster goes on and off. Young worker bands may not overlap when written through the rule (the model's message) | T6/T6b/T6c | pass |
| T7 | shell byte-identical: before code (port 8070, P7a shell) vs this branch (8069) on the same database copy — outerHTML of Add employee **9,721** chars, Leave policies **18,302**, Workforce setup **29,298** — identical hashes (and `GsRowPanel` checked absent on 8070, present on 8069). Plus `test_33` (additive) | walk + pb_guided_studio | pass |
| T8 | no "Odoo" in any new string; 120 new words in `pb_settings.pot` AND `vi_VN.po` (appended one line each, SF57); T10 checks every `_t` and template word. `PoFileReader` parse clean: pb_settings 1,040 entries (pot and vi), pb_guided_studio 37 (pot, vi, id — no new shell word: Close/Save/Cancel already there), pb_payroll_ai_insights vi 409 | T10, test_26, parse script | pass |

## 3. What is changed in place now

| Page › Step | In place | Saved through | More options |
|---|---|---|---|
| Learning › Report pack / Reminders / Feedback / Day one | the tab's switches and fields, each with the Learning screen's own sentence under it ("Reminders go to the person 3, 1 and 0 days before…" — it changes with the value) | `pb.training.settings_set` (one value at a time; head of training only, others read: "Only the head of training can change these.") | yes — the email preview and "Send me a test" |
| Learning › Country packs | `PbRequiredSettings packsOnly` shown as it is | its own buttons | none |
| Expenses › How claims are paid | "Approved claims are paid" (By finance / In the next pay run, with "Last changed by …"), the approved-claims line, "Claims may go over the yearly limit" | `pb.settings.claims_pay_save` → the pop-up's own `action_save` (its gate + the reader's own companies) | none |
| Calendar › Personal connections | the Calendar hub's own Connect lens shown as it is | its own buttons | none |
| Calendar › Calendar providers | per provider: Application client ID, client secret (Set · Replace), "Synchronisation is paused" | `pb.shared.calendar.save_provider_configuration` (system only) | none |
| Compliance › Young worker rules | Night starts at / ends at ("22:00"), age bands (band, from age, under age, hours a day / week, no overtime, no night work) | ORM: the rule; bands THROUGH the rule (SF60) | yes — adding or removing a band, the rule's note |
| Main › About Payobook | three tabs: What's new and Plan & usage as they are; Support access = the switch + the trail as read-only rows (when, who, why, what happened, screens opened) | `pb.tenancy.support_set_allowed` (access managers only; the card is only offered to them) | none |
| Main › AI providers | `ProviderConnections` once per purpose (AI Insights, Document OCR) — enable / disable / test | its own buttons (`payroll.ai.config.settings_*`) | none |
| Home › Templates | list (template, subject line, when to use it, on) + side panel: the message in the system's own HTML editor, posters (add / take off) | ORM under the reader's rights; the panel's Save saves the editor's record | yes — "Use it" and ordering |
| People › Journey checklists | list (checklist, for, country, steps, on) + side panel (460 px): the steps as a nested list (step, kind, who does it, days after, escalate after, blocks final pay), add a step | ORM | in the panel: "More options: emails, letters and questions" opens the checklist's full form |
| Talent › Goal templates | list (template, the goal as written, jobs, departments, on) + side panel: why it matters, key results, notes | ORM; panel Save | yes — jobs and departments it is offered to |

Every change: "Saved" by the control, toast "<step> changed" with **Undo** (then "Changed back"); a refused change puts
the box back and shows the server's plain message. **No Undo**: a calendar client ID + secret (nothing earlier to put
back), adding a journey step (no archive exists for steps). Embedded screens (Country packs, Personal connections, AI
providers, What's new, Plan & usage) keep their own buttons and messages.

## 4. Behind "More options", and why

Learning's email preview and test send (they send email; the full screen has them); adding or removing a young worker age
band (a band has no `active`, so removing one would be a delete; a new band changes who is protected and needs both ages);
announcement templates' "Use it" and order; a journey step's email, letter and questions (rarely used, a JSON question
list) and removing a step (no `active`); a goal template's jobs and departments (many-to-many pickers).

## 5. Walks

Local `sf_p7b_ui` (= `sf_p7a_walk` + this branch), walk user with a run-time password (scratch file, never in the repo;
deleted at the end) and the roles the steps need, headless shell over CDP (SF28; the DevTools browser was held by
another session; port 9444, SF65). Server copy: `claude_clone` (p0clone).

| # | Local | Server copy |
|---|---|---|
| W1 | Learning (5), Expenses (How claims are paid), Calendar (2), Compliance, Home (Templates), People (Journey checklists), Talent (Goal templates), main (About Payobook, AI providers): every converted step draws its editor in the middle; the only buttons left are "More options" where listed above (P8 builders keep Open) | same on the copy |
| W2 | Journey steps: rename → toast + Undo → back; add "Walk laptop ready" + Enter → 9 steps, list count follows. Templates: add (toast "Added. Open it to write the message."), message typed in the editor → Save → saved, poster uploaded → listed, toast + Undo. Goal templates: add (switched off), empty "why" refused under the panel, save → Undo → back; switch on; switch off asks → off. How claims are paid: route change + Undo; over-the-limit switch + Undo. Learning: Day one switch → sentence changes → Undo; a bad email refused ("not-an-email is not an email address."), a number out of range refused ("between 0 and 60"), 4 → the sentence says 4 → Undo. Calendar providers: pause before set-up refused in the server's words; client ID waits for its secret; secret saved → "Set", "Ready for people to connect"; the secret is nowhere in the page or in the read; pause + Undo. Young worker: "25:00" refused, 21:30 + Undo, an overlapping band refused with the model's message, hours + Undo. About: three tabs, no back chip and no page header in the embeds; Support access off asks (Cancel keeps it on) | all pass on the copy (same results; p0clone data) |
| W3 | Row panel: opens on the row's arrow and on a click on the row's words, focus on its title, Escape and × close it; 1440 px: 340 px column beside the list (460 for the steps); 1200 px: a drawer on the right with a dimmed page; 690 px: a full-width sheet from the bottom | panel 460 px beside the list at 1440 |
| W4 | First time on Home, People, Talent, Expenses, Calendar, Compliance, Learning: the P7b steps draw in place under "Ready with defaults"; Learning's needed step Country packs: switching a pack on in the embed, then moving on → "Done", "Needed first · 1 of 1" (SF64) | — |
| W5 | 1440 / 1280 / 700 px on the seven converted pages: no sideways scroll of the page, the root or the stage; the nested steps list scrolls sideways inside the panel (the block's contract). Contrast: first pass found the panel's eyebrow and two sub-headings at 2.64:1 (the shell's faint label colour) → new muted classes; worst now 4.76:1; focus ring on fields and cells | calendar providers looked at, 1280 |
| W6 | Vietnamese: "Mẫu · Tiêu đề email · Khi nào dùng · Bật · Mở nội dung", panel "Nội dung và áp phích", "Thêm áp phích"; "Ban đêm bắt đầu lúc", "Nhóm tuổi", "Không làm thêm giờ"; "Mã ứng dụng (Client ID)", "Đã đặt · Thay", "Đang tạm dừng đồng bộ". The embedded Personal connections screen stays English (pb_hiring has no Vietnamese for it — pre-existing) | — |
| W7 | console: 0 errors and 0 warnings on every walk | 0 |

Screenshots were looked at and deleted.

## 6. Server test copy

`ops/claude_clone.sh up pb_settings,pb_guided_studio,pb_payroll_ai_insights` (WHO "Opus SETTINGSFLOW P7b clone"):
16:38–16:44 UTC, p0clone → `claude_clone`, upgraded with 0 ERROR / CRITICAL, `127.0.0.1:8099` answered 200; the walk
user's password and roles set on the copy only (odoo shell, password through stdin, never on disk); W1–W3 walked through
an ssh tunnel; `drop` 16:49 UTC: service inactive, database gone, `/tmp/claude-clone` gone. Every START has its DONE
(SF52). `odoo-server`, nginx and PostgreSQL were not touched.

## 7. Release

Deploy notes read first: no START open (the copy's START/DONE pairs closed), last release Opus P7a 15:52 UTC; no pending
row of another session in the log, so nothing else was carried. **First attempt** 16:50 UTC (3:50 am Sydney):
`RESULT: LOCK_FAILED` after 600 s — the server's storage tidy-up (`storage_maintenance.py tmp --apply`, root cron) held the
release lock from about 16:14 to 17:03 UTC (SF66); the script stopped before doing anything ("0s down", nothing copied,
a FAILED line in the notes). **Second attempt** once the tidy-up had finished. Line written by the script:

`2026-12-07 17:03 UTC | Opus SETTINGSFLOW P7b | START … 17:12 UTC | DONE | pb_settings,pb_guided_studio,pb_payroll_ai_insights | payobook,payobook_template,p0clone,rize,sudima | 501s down, 519s total | tier=normal commit=444a8d883 backup=nightly` — **RESULT: OK** (8 December 2026, 4:03–4:12 am Sydney; module trees = `fcb7c3547`).

**Versions** (installed = manifest on all five databases): pb_settings 19.0.1.17.0 · pb_guided_studio 19.0.1.9.0 ·
pb_payroll_ai_insights 19.0.3.14.9. Every upgrade EXIT=0 errors=0 (payobook 118 s, the others ~90 s); backups = last
night's nightly (21 h old, OK); scheduled jobs restored (same counts before and after: 64 / 42 / 51 / 94 / 92); all five
warmed 200.

**Content**: the three module trees on the server hash byte-identical to the commit (skipping `__pycache__`, `*.pyc`,
`.DS_Store`). **Server log** since 17:03 UTC: 0 ERROR / CRITICAL; only the start-up's usual registry warnings
(`_sql_constraints`, a model without `_description`).

**Live look on payobook.com** (QA login, password read at run time and never written; only rail steps clicked — no
field, switch, row, panel or button touched): main › AI providers (two purposes, in place) and About Payobook (What's new,
Plan & usage tabs; no Support access tab — the QA login does not manage permissions); Home › Templates, People › Journey
checklists, Talent › Goal templates (lists with the row arrow, More options); Expenses › How claims are paid; Learning ›
Day one / Reminders / Feedback / Report pack (fields), Country packs (the embedded screen's own "These settings are for
the training team" — the QA login is not on the training team); Calendar › Personal connections and Calendar providers
(Google shows "Ready for people to connect", the secret only as Set); Compliance › Young worker rules. Console: 0 errors.

## 8. Deviations

1. **Shell additions** (pb_guided_studio 19.0.1.9.0, additive, T7 byte-identical): `GsListEditor` `onOpen` / `openLabel` /
   `openRow` (a trailing arrow on each row; a click on the row's words opens it too) and the new part `GsRowPanel` with an
   optional `wide` (460 px) for a list inside the panel — the journey steps have six columns.
2. **AI providers**: `ProviderSettings` is a Dialog body and cannot be mounted (SF61). Its body was split into
   `ProviderConnections` (same template, same words, the dialog draws it unchanged) and registered in a new soft
   registry `pb_settings_embed`; pb_payroll_ai_insights released (19.0.3.14.9). Its PayAI Settings paragraph now names
   the P7b steps (SF8).
3. **About** is one step with three cards: drawn as three small tabs (What's new, Plan & usage, Support access); the
   Support access tab exists only when the card does (access managers, SF62).
4. **Support access** uses the switch and the trail's own server half, not the Support page component (the handover
   lists it as fields + rows); the trail's per-row screen list is a count ("Screens opened"), the full list stays on
   the page's own screen, which the step no longer links to (more: false — the trail is the same).
5. **Calendar providers**: a new client ID is not saved alone (the server's rule: it needs its matching secret) — it
   waits in the box with "Now paste the matching client secret. Both are saved together."; ID + secret have no Undo.
6. **Young worker rules**: bands are written through their rule (SF60); no add / remove in place (see §4).
7. **Templates' message** uses the system's own HTML field inside a standalone record (`Record` + `Field` from the web
   client), saved by the panel's Save; posters are saved at once (each with Undo). Goal templates' new lines start
   switched off (the model requires a "why"; the name is used until it is written).
8. **Journey checklists' steps**: no Undo for adding a step and no removal (no `active` on steps); edits have Undo.
9. **Leaving an embedded step** reads its facts and First time's marks again (SF64), so Country packs becomes "Done".
10. **Country packs for a reader outside the training team** shows the embedded screen's own refusal panel (the step
    cannot know beforehand without a second read); every other P7b step falls back to facts + Open for a reader who may
    not look.
11. No Learn lesson pointed at a removed Open button for these steps; nothing changed in Learn.

## 9. New gotchas (ledger)

SF59 a getter's `this` through a template scope; SF60 the young worker overlap check lives on the rule; SF61 how an
existing screen is embedded (find it at run time, empty breadcrumbs, header CSS, split a Dialog body); SF62 Support
access card arrives 2.5 s after load; SF63 `.pbsf-area` is taken; SF64 refresh after leaving an embed; SF65 walk
traps (HTML editor dirtiness, `onerror` alerts, CDP port); SF66 the storage tidy-up holds the release lock.

## 10. For P8

- **Embedding a screen in a Settings step** (`SettingsEmbed`, settings_inplace.js): `{Component, props, className}`;
  it wraps the child in `useSubEnv({config: {...env.config, breadcrumbs: [], setDisplayName: () => {}}})`. That alone
  hides every `HubBackChip` that came from `hubBack(props)` with no `pb_back` (it reads `env.config.breadcrumbs`) and stops
  the child renaming the page. It does NOT hide a chip opened with an explicit `pb_back` (P8's builders read
  `props.action.context`; pass no `action` and they fall back to `fromStack`) — Workflow Studio *writes*
  `props.action.context` and will throw without an `action` (inventory Finding 2). Headers are hidden per screen in
  `settings_studio.scss` under `.pbsf-embed` (`.pbtn-wn-head`, `.pbcal > h1`; `.pbim.pbim-page` loses its padding and
  background). Find components at run time: `registry.category("actions").get(tag)` (client actions), the hub's own lens
  definition (`card.embed`, set in `workspace_settings.js` for a menu's lens card), or `registry.category("pb_settings_embed")`
  filled by the owning module. Never import them (pb_settings must not depend on them).
- **INPLACE** `{kind: "embed", embed: "<name>"}` + a branch in `SettingsInPlace.embeds`; `WIDE_KINDS` (settings_inplace.js)
  decides which kinds get the wide middle — P8's "settings list shrunk to icons" can key on a new kind there.
- An embedded screen saves on its own: `SettingsStudio` re-reads the step's facts and First time's marks when the reader
  leaves an `embed` step (SF64). A builder that knows when it saved could call a `refresh` prop instead.
- **GsRowPanel** (`@pb_guided_studio/js/parts`): props `title, onClose, line?, eyebrow?, onSave?, saving?, canSave?, wide?`,
  default slot = content, optional `footer` slot beside Cancel / Save; the host wraps list + panel in
  `<div class="pbgs-rp-wrap is-open">`. ≥ 1240 px a sticky 340 / 460 px column beside the list; 700–1239 px a fixed right
  drawer over a dimmed page (z 1041, below the shell's confirm dialog at 1060); < 700 px a bottom sheet (88 vh). Escape and ×
  close it; focus lands on its title. `GsListEditor` opens it with `onOpen(row)`, `openLabel`, `openRow` (row highlighted).
  P8's approval-matrix step panel is the same part.
- A list adapter's `panel: {kind: "text" | "message" | "steps", model, label(), line(), fields?}` (settings_inplace.js)
  is the pattern: "text" = textareas saved by the panel's Save with Undo; "message" = a standalone `Record` + `Field`
  (any field widget the web client registers, e.g. `html`) saved by the record; "steps" = a nested `GsListEditor`.
  Callback objects for such children are made in `setup()` (SF59).
- Local databases kept: `sf_p7a_base`, `sf_p7a_walk`; this phase's `sf_p7b_ui` (walk data) was kept for P8; the test
  copies were dropped.
