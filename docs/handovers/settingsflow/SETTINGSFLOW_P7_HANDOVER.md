# SETTINGSFLOW P7 — "Everything in place", part 2: the remaining lists and choices (handover)

Architect: Fable, 2026-12-07. Builders: Opus (P7a, then P7b — two agents, two releases). Read first:
`SETTINGSFLOW_PROGRAM.md`, `SETTINGSFLOW_LEDGER.md` (SF-R1…R18, SF1–SF43+), **`SETTINGSFLOW_P6_HANDOVER.md` +
`SETTINGSFLOW_P6_REPORT.md`** (the `GsFields` / `GsListEditor` blocks and how a list is configured — reuse them,
never fork them), **`SETTINGSFLOW_INVENTORY.md`** (every remaining step with file:line facts), the approved
prototype `docs/design/settings-inplace-poc.html`, and `AGENTS.md` (release hours, PENDING log, testing — binding).

Worktree `/Users/adity/Documents/GitHub/gitlocal-worktrees/settingsflow`, branch `settingsflow` (fetch + rebase on
`origin/19.1` first).

## 0. Standing rules (unchanged from P6)
- SF-R18: every setting changes in the middle area; no "Open" for a normal change. A quiet "More options" link only
  where the full screen holds rarely used extras.
- "Odoo" never in a user-visible string. Shell changes additive (SF-R9); Add employee / Leave policies / Workforce
  setup byte-identical. Reader's own rights (SF-R8); read-only rows for readers without write rights.
- Rows are archived, never hard-deleted, and only after a confirm. Undo toast after every save.
- No live data change. Releases only in Sydney hours; if closed, "Ready — waiting for release hours" and stop.
  Never `abm`, never force-push, never `OWNER_APPROVED_RELEASE` yourself.
- Facts and lists are company-scoped exactly as the model's record rules say — never widen with `sudo()` for a read
  a normal user could not do.

## 1. Facts (architect-verified on the live server, 2026-12-07)
- All five DBs have installed: pb_business_trip, pb_clock, pb_expense_allowance, pb_expense_payroll, pb_goals,
  pb_group, pb_hr_comm, pb_lifecycle, pb_pay, pb_training, pb_voice, **pb_workforce_setup**, pb_young_worker.
- Because pb_workforce_setup is installed everywhere, the Workforce "Attendance calculation" category is removed
  (`takeover.js:70-72`) and Attendance connectors open the Workforce setup studio — those are P8, not P7.
- Everything else: `SETTINGSFLOW_INVENTORY.md`. Treat its line numbers as a map, not gospel; record surprises as SF44+.

## 2. P7a — plain lists (one `GsListEditor` each; config only, no new block code)
**Recipe (P6 report §8 — follow it exactly):** each list = one line in `INPLACE` + one adapter in `LISTS` in
`pb_settings/static/src/js/settings_inplace.js` (`load` → `{rows,total,canWrite}` / `null`, `columns`, `save`, optional
`add`, `remove`/`restore`, `removeAsk`). Prefer the screen's existing facade; for a plain list/form model with no
facade the adapter calls the ORM service directly (`searchRead`, `write`, `create`, `action_archive` /
`action_unarchive`) — access rights and record rules then do the checking, no `sudo`. `canWrite` from
`check_access_rights`-style probing (`orm.call(model, "has_access", ["write"])` or the model's own rule — say which
in the report). Ask for the wide middle (`wideStep`, SF49) for 4+ columns. Mind SF44 (t-set over a getter).

| Page › Step | Model | Columns (drop any the model lacks; say so) | Add / archive |
|---|---|---|---|
| Home › Who looks after them | `action_pb_hr_comm_default` model | company (static when one company), person, note | add; remove = archive if model has `active`, else refuse removal |
| People › Pay bands | `pb.pay.band` | family, level, country, min, mid, max, from, to, people (static) | add; archive |
| Hiring › What a panel scores on | `pb.hiring.criterion` | name, help text, on | add; archive |
| Hiring › What a background check covers | `pb.hiring.bgv.template` | name, help text, required, on | add; archive |
| Hiring › What a joiner is asked for | `pb.hiring.doc.template` | name, help text, required, on | add; archive |
| Expenses › Per-diem policies | `pb.trip.policy` (check name) | name, country, city tier, rate, currency, paid via | add; archive if `active` |
| Expenses › Trip expense categories | trip expense category model | name (drag order = sequence if the block supports it, else number) | add |
| Expenses › Yearly claim limits | `pb.expense.allowance` (check name) | year, expense type, person, amount, currency, note | add |
| Talent › Goal years | `pb.goal.cycle` | name, start, end, mid-year date, days to submit, state (static) | add; state buttons only if the block has row actions — else keep state static and list in report |
| Talent › Question library | `pb_voice` library model | question, kind, theme, options, on | add; archive |
| Main › Group (second button) | `res.currency.rate` | date, currency, rate (newest first, paged at 50) | add |
| Main › Companies & Tenants (first button, platform only) | `res.company` | name, country, currency (static) | no add/remove here (company creation stays where it is today — "More options") |

The Group room and Tenants console in the same categories are P8 builders: leave their Open buttons for now.

## 3. P7b — choices, embeds and lists with a row panel
| Page › Step | In place | Notes |
|---|---|---|
| Learning › Report pack, Reminders, Feedback, Day one | `GsFields` driven by the existing learning settings read/save (`learning_settings.js` `settings_set`; fields per tab in `learning_settings.xml:88-120`) | head of training only can save; others read-only |
| Learning › Country packs | mount `PbRequiredSettings packsOnly` inline (precedent `learning_settings.xml:145`) | |
| Expenses › How claims are paid | `paid_by` pick + "Allow above the limit" switch on the current company | find the real write gate behind `action_save`; the inline save must apply the same gate (test it) |
| Calendar › Personal connections | mount `SharedCalendar {connectionsOnly}` inline | the user's own accounts |
| Calendar › Calendar providers | per provider: client ID, client secret (write-only, never read back), paused switch | system only; test the secret never comes back |
| Compliance › Young worker rules | night from / night to fields + age bands as a small `GsListEditor` | one rule per company (hook-created) |
| About › Support access | the allow switch + the access log (read-only rows) | access manager only |
| About › What's new, Plan & usage | show the existing content inline, read-only, without its back chip | not settings — no save |
| Main › AI providers | the existing `ProviderSettings` component inline (props `purpose`, `title`, `close` = no-op), one per purpose | it is a Dialog body today; mount the component, not the action |
| Home › Templates | list (name, subject, note, on) + **row panel** (the prototype's right-hand side panel) for the message body (HTML editor) and posters | panel opens on row click; Save in panel; Undo toast |
| People › Journey checklists | list (name, kind, country, steps static, on) + row panel holding the step list as a nested `GsListEditor` (name, kind, who, days after, escalate after, blocks) | rarely used step fields (letter template, questions) behind "More options" in the panel |
| Talent › Goal templates | list (name, title, jobs, departments) + row panel for description / key results | |

If the row panel does not exist in `pb_guided_studio` after P6, P7b builds it once, additively (`GsRowPanel`), matching
the prototype's approval-matrix side panel (340 px; a full-width sheet under 700 px).

## 4. Not in P7 (leave as today)
All BUILDER steps in the inventory (P8). "Original application settings" (platform-only links to the system's own
settings — keep as links). Review rosters and hours (operational, and hidden by the Workforce takeover).

## 5. Tests (numbered; per part)
T1 every new list reads and writes only its own model + fields, under the reader's rights; a reader without write
   rights gets read-only rows (one test per model family, table-driven is fine).
T2 archive needs the confirm flag; no list hard-deletes.
T3 company scoping: a two-company test for one `'|'` model and one `in` model — rows of the other company never show.
T4 (P7b) Calendar provider secret and any other secret are never returned by a read.
T5 (P7b) "How claims are paid" and Learning saves refuse a user without the real gate.
T6 (P7b) Journey checklist nested steps save on the right checklist; Templates body round-trips HTML safely
   (sanitised as the model's own field does).
T7 shell byte-identical for Add employee / Leave policies / Workforce setup (SF-R9).
T8 no "Odoo" in any new user-visible string; `.pot` + `vi_VN.po` updated (SF16); PoFileReader parse clean.
Run touched suites before/after; report the failing-name diff (no new failing name).

## 6. Walks (local — `sf_p6_base` / `sf_p6_ui` are kept; then the server test copy `ops/claude_clone.sh`, SF51/SF52: always close its START with DONE)
W1 each page's Settings: every converted step shows its editor in the middle, no Open button (except P8 builders).
W2 edit, add, archive-with-confirm, Undo on at least one list per page.
W3 (P7b) a row panel: open, edit, save, close; at 700 px it becomes a sheet.
W4 First time mode on every page still works.
W5 1440 / 1280 / 700 px: no page-level sideways scroll; contrast ≥ 4.5:1; focus visible.
W6 Vietnamese. W7 console clean. Delete every screenshot.

## 7. Release (AGENTS.md)
PENDING row on `19.1` when you start ("Settings in place, part 2a/2b — In preparation"); ready after §6; release only
in hours with `WHO="Opus SETTINGSFLOW P7a|P7b" tools/release.sh normal "<modules>" "<modules>"`; verify all five DBs
(versions, byte-identical trees, log clean), look-only check on payobook.com as the QA user; move the row to Released.

## 8. Report — `SETTINGSFLOW_P7A_REPORT.md` / `SETTINGSFLOW_P7B_REPORT.md`
Commits; tests before/after; T/W results; columns dropped or mapped; anything behind "More options" and why; release
time + versions or "waiting for hours"; deviations; new gotchas SF44+; for P7b also the embed facts P8 needs
(what hiding a mounted component's back chip took).
