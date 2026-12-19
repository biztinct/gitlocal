# SETTINGSFLOW P6 — report ("everything in place", part 1: fields and the list editor)

Built from `SETTINGSFLOW_P6_HANDOVER.md` in worktree `gitlocal-worktrees/settingsflow` (branch `settingsflow`).
Ledger: `SETTINGSFLOW_LEDGER.md` (new gotchas SF44–SF52).

## 1. Commits on `19.1`

| Commit | What |
|---|---|
| `765914afa` | handover, SF-R18, prototype, pending row (architect) |
| `3a1b970a5` | SETTINGSFLOW P6: everything in place, part 1 — fields and the list editor (+ `ops/claude_clone.sh`, ledger SF44–SF51) |
| `5d7225da9` | deployment log: P6 ready — **released** (the module trees are those of `3a1b970a5`) |
| this commit | this report, programme state, deployment log (released), ledger SF52, `claude_clone.sh` writes DONE on an error |

`origin/19.1` did not move during the build; pushed fast-forward, nothing rewritten.

## 2. Tests (local, `~/odoo19`, copies of `sf_p6_base` = `sf_base` + `pb_org_structure`, `pb_demo_seed`)

Same command both sides: `-u <6 suites> --test-enable --test-tags /<6 suites>`. Before = `765914afa`'s six modules
(`git archive`) in a folder ahead of the worktree; after = this branch's six modules copied the same way.

| Suite (odoo.tests.stats) | Before | After |
|---|---|---|
| pb_settings | 193 | **212** (`test_settings_inplace`, 8 tests; the counter moves by 19) |
| pb_guided_studio | 10 | **12** (test_30, test_31) |
| pb_org_structure | 14 | **18** (`test_settings_jobs`, 2 tests) |
| pb_demo_seed | 23 | **28** (`test_settings_demo`, 3 tests) |
| pb_leave_setup | 100 | 100 |
| pb_payroll_ai_insights | 178 | 178 |
| **total** | 394 run — 5 failed, 4 errors | 410 run — 5 failed, 4 errors, **the same 9 names** (diffed) |

**Failing-name diff: none new, none gone.** The 9 baseline names (all on the before side too; frozen-folder
artefacts, and a local copy with no AI provider): pb_guided_studio `TestGuidedStudioStatic.test_22` (walks the
sibling `pb_import_kit` folder); pb_settings `TestSettingsHomes.test_t1`, `TestStepWords.test_t4` (sibling
folders); pb_leave_setup `TestPolicyStatic.test_22_policy_assets`, `TestPortalHttp.test_p4_the_page`,
`TestStarters.test_r2_nothing_on_install`; pb_payroll_ai_insights `TestEgressSeams.test_04e`,
`TestOneSession.test_01`, `TestOneChatConversation.test_1_17`. Run again in the real layout (worktree only, no
frozen folders), pb_settings + pb_guided_studio: **212 + 12 tests, 0 failed, 0 errors**.

Three earlier tests deliberately amended for SF-R18 (listed, not hidden):
- `TestInlineSections.test_t1` — `INLINE_SECTIONS` now also holds `zoho_sso`, `branding`.
- `TestInlineSections.test_t1f` — Zoho / Branding are readable now (without secret / picture bytes, T2/T3);
  non-sections are still refused.
- `TestFirstTimeStatic.test_t8` (P4) — the email lead's words are now "Email is off here. Add a sender below."
- `TestSettingsInlineStatic.test_t7` keeps its assertion that the P3 `INLINE` map does not name Zoho / Branding /
  Demo data (they live in `INPLACE` now); only its comment changed.

| # | Test | Where | Result |
|---|---|---|---|
| T1 | each new section saves only its own fields; non-administrators refused (read, save, page facts carry no values); email sender: same rights pair as the pop-up | `test_settings_inplace` T1, T2b | pass |
| T2 | `pb_read_section('zoho_sso')` never holds the client secret (only `pb_zoho_sso_client_secret__set`), also not through `step_facts`; a blank secret keeps the saved one; the email answer never holds the password; no transient keeps it | T2, T2b | pass |
| T3 | Branding round trip; loading logo read back as `/web/image/<id>`, never base64; bad colour / empty name refused | T3 | pass |
| T4 | Your company changes the reader's OWN company only, even with another company in the request context; logo as a URL; P4 done rule follows the country | T4 | pass |
| T5 | Demo remove refused unless `confirmed is True` (False, None, "yes", 1 all refused, the panel's Remove not called); Add reuses `action_load` on this company's world; the adopted panel is never the step's world; platform administrators only | `pb_demo_seed/test_settings_demo` | pass |
| T6 | Overtime: the first change makes a row for THIS company copied from the shared caps; the shared row and other companies never move; negative / more hours than the period / other fields refused; an attendance officer reads but cannot save; no right = refused. **The model has no legal-cap rule**, so there is nothing to refuse "above the legal cap" (asserted) | T6, T6b | pass |
| T7 | `GsListEditor` contract (Python static, as the shell already does): props, page of 50, Show more, every column type, read-only branch, Enter adds, archive asked first, message under the cell, sideways scroll inside the card | `pb_guided_studio` test_30 | pass |
| T8 | Kinds of leave: add (starts off), rename, switch on refused until pay is decided, archive, reader without the right gets `can_write: false` and every save refused. Job structure: add (duplicate refused), rename, level (another company's refused), archive (never delete; refused while people hold it), Undo, officer read-only | `test_settings_inplace` T8; `pb_org_structure/test_settings_jobs` | pass |
| T9 | shell additivity: new part names only, old parts' props unchanged, `.pbgs-fld` / `.pbgs-lst` only in the new templates; **and** W9 below (byte-identical) | test_31 + W9 | pass |
| T10 | no "Odoo"; every `_t` and template word of the new code in `pb_settings.pot` AND `vi_VN.po`; every `INPLACE` ref a real step ref, every section a real readable `SECTIONS` key; no `smtp_pass` / secret read in the client; every list save goes through the owning screen's own server half | T10 | pass |

## 3. What is changed in place now (EN words; VI in `vi_VN.po`)

| Step | In place | Saved through | More options |
|---|---|---|---|
| Your company | Company name, Tax number (the country's own label), Country, Logo (picture + preview) | `pb.company.profile.save` (its whitelist, the reader's own company) | yes — address, phone, registration number, history |
| Outgoing email | With a sender: "Sending is on" (asks first), Server address, Port, Security, User name, Password (Set · Replace), Emails come from; without: the "Add a sender" form (starts switched off). Send a test email to me kept; the amber warning kept | `pb.settings.email_sender_save` → the pop-up's own wizard `action_save` (`may_manage_email`) | yes — the password-reset email template |
| Branding | Product name, Main colour (picker + hex), Website, Loading screen logo | `pb_save_section('branding')` | yes — "Name to replace" |
| Zoho single sign-on | Sign in with Zoho is on, Client ID, Client secret (Set · Replace), Zoho region, Allowed email domains, Link existing people by email; "Give Zoho this address" shows the redirect address | `pb_save_section('zoho_sso')` (region checked against the approved list) | yes — default destination |
| Demo data | "N demo people", Add demo people / Remove demo people, each asked first (Remove names the count) | `pb.settings.demo_add` / `demo_remove(confirmed=True)` → the panel's own `action_load` / `action_remove` | yes — choose a world, "What would be removed" |
| Overtime ceilings (Workforce) | Six caps (a day, a week, two weeks, a month, a year, a year in special sectors), "Default: 40 h" beside each, 0 = not limited; read-only for an attendance officer | `pb.settings.ot_ceiling_save` (this company's row) | **none** (the full screen holds nothing more) |
| Kinds of leave (Workforce) | list | `pb.leave.setup.save_kind` / `set_active` | yes — the Kinds of leave drawer (rules, earning, approvals) |
| Job structure (People) | list | `pb.org.structure.save_job` / `add_job` / `set_job_active` | yes — levels, cost centres, hiring pause |

Every change: "Saved" by the control, toast "<step> changed" with **Undo** (then "Changed back"); a refused change
puts the box back and shows the server's plain message under it. **No Undo** (there is nothing earlier to put back):
a picture upload, a secret or password, Add / Remove demo people, adding a kind of leave (it starts switched off).
Adding a job has Undo (it archives the new job). The facts card is gone from these steps; their live facts stay in
the rail line (Overtime's fact now reads "Each month: 40 h" instead of "Rules: 1"; the Demo data fact counts again,
SF46). P3 steps' "More options" became the same quiet link.

### §1.3 columns — mapped / dropped

| List | Column (handover) | Real field | Notes |
|---|---|---|---|
| Kinds of leave | Kind | `name` | text |
| | Days a year | `pb_ls_days_per_year` | editable only for a kind that builds up; otherwise the row says "Given by HR" / "Not counted"; a kind under a leave policy says "Set by your leave policy" |
| | Paid | `pb_pay_treatment` (+ `pb_pay_funding`) | **mapped to a "Pay" choice** (Paid / Unpaid / Not decided yet; "Partly paid" shown when set) — the model has four states, not a yes/no; choosing Paid sets the company as payer unless a payer is already chosen |
| | On | `active` via `set_active` | switching off asks first ("Switch off …? People can no longer ask for it. Days already given stay.") — this is the archive |
| Job structure | Job | `name` | text; new rename + add in the facade |
| | Level | `pb_level_id` | choice of the job's company's levels + "No level" |
| | People | `no_of_employee` | static |
| | Hiring now | open hiring requests (`pb.hiring.requisition` state open) / `pb_hiring_paused` | **static, not a switch** (deviation 2): "2 open" / "Paused" / "No" |

## 4. Walks

Local `sf_p6_ui` (= `sf_p6_base` + this branch, assets purged), walk user with a run-time password (never written
in the repo), headless shell over CDP (SF28: the DevTools browser was held by another session).
Server copy: `claude_clone` (below). 0 console errors on every walk, local and server.

| # | Local | Server copy |
|---|---|---|
| W1 | Your company: name → Saved + toast + rail "Company: DEMO Farms Walk" → Undo → back; tax number + Undo; logo upload → preview, toast without Undo. Branding: product name → rail + side preview → Undo; "blue" → "Type a colour like #5A4BB0.", box put back; colour → side bar recoloured → Undo. Zoho: switch on → rail On → Undo; Client ID; secret → "Set · Replace", the secret is nowhere in the page; region → Undo. Outgoing email (no own sender): "Add a sender" form → Added (switched off); port 587 → Undo → 465; "Sending is on" asks → on → Undo → off; password nowhere in the page; Send a test → "Could not send: the mail server did not answer…". Demo data on `sf_p6_ui` (not a demo database): Add → the panel's answer "There is no approval set up for this yet…" (SF47); on a `…_walk` copy: Add → "5 demo people", Remove asks "Remove 5 demo people?" → "Demo data mostly removed…" (the panel's own message; 3 refused leave requests stay — SF47) | the same, on a p0clone copy: all pass ("Email is off here. Add a sender below." lead, p0clone is quiet); Demo data not installed on p0clone |
| W2 | Overtime: month 30 → rail "Each month: 30 h", side picture → Undo → 40; day 30 → "That is more hours than the period has (24 at most).", box back to 4; no More options. Kinds of leave: days +1 → Undo; rename → Undo; "Walk study leave" + Enter → "Added, switched off…"; switch on refused under the cell ("Choose how this kind is paid before switching it on."); Pay → Paid; on; off asks (Cancel keeps it on; Switch off) → Undo → on | same (6 kinds; none builds up, so the days cell is read-only words everywhere) |
| W3 | Job structure: rename → Undo; level → Staff → Undo → No level; "Walk warehouse lead" + Enter → row "0 · No", rail "Jobs: 5"; the same name again → "There is already a job called …" under the add row; archive asks → gone → Undo → back | p0clone has no jobs: empty state "No jobs yet. Add the first one below." → add → rename + Undo → archive → empty again |
| W4 | Live flags removed (through the ORM): main opens in First time, Your company is a needed step with its fields in place ("Next: Access & delegation"); country cleared → "Needed first", meter 1 of 3; country set → "Done", 2 of 3. People and Workforce pages in First time: Job structure / Kinds of leave lists render and count as Done | — |
| W5 | 1440 / 1280 / 700 px on Your company, Outgoing email, Zoho, Kinds of leave, Overtime, Job structure: no sideways scroll of the page, the root or the stage; lists fit (no scroll inside the card) with the wide middle; worst label contrast 4.76:1 (muted ink on white); focus ring on inputs. Found and fixed: inside the Workforce / People hubs the middle was ~380 px at 1440 px and the list scrolled inside its card → `pbgs--wide` for lists and Overtime (SF49) | same numbers on the copy |
| W6 | Vietnamese: "Tên công ty", "Mã số thuế", "Khóa bí mật (Client secret)", "Đã đặt · Thay", "Đang bật gửi email", "Thêm máy chủ gửi", "0 người mẫu", "Thêm người mẫu", list headers "LOẠI NGHỈ · SỐ NGÀY MỖI NĂM · LƯƠNG · BẬT", "Có lương / Không lương / Chưa quyết định", "Do Nhân sự cấp" | — |
| W7 | console: 0 errors / warnings from Settings code on every walk | 0 |
| W9 (T9) | before code (port 8070) vs this branch (8069), same database copy: the shell's outerHTML for Add employee (9,688 chars), Leave policies (18,302) and Workforce setup (29,298) — **byte-identical** (same hash) | — |

Screenshots were looked at and deleted.

## 5. Server test copy (§6)

`ops/claude_clone.sh` (committed): `up <modules>`, `status`, `tunnel`, `stop`, `drop`. Rails as the handover
states, plus one more found on the way (SF51): the copy database is **owned by postgres**, so the live server
neither lists it, serves it, nor runs its scheduled jobs; the copy's own process names it with `-d` and an empty
`--db-filter` (instead of `--db-filter=^claude_clone$`, which would make it invisible to the copy itself). The
copy's modules are this commit's custom modules (git archive of HEAD) in `/tmp/claude-clone/addons`, ahead of the
server's own addons directory, which is only read (instead of copying the 1.3 GB standard addons). The p0clone
filestore is hard-linked into the copy's own data directory so pictures show.

Run on 2026-12-07 13:13–13:25 UTC (deploy notes START / DONE lines; two earlier starts at 13:11 stopped before
anything ran — script fixes — and were closed with DONE lines at 14:01, SF52): p0clone → `claude_clone`, neutralised, 6 modules upgraded in
1 min 48 s (0 ERROR / CRITICAL), `127.0.0.1:8099` answered 200, W1–W3 + W5 walked through an ssh tunnel (all pass,
0 console errors), then `drop`: service gone, database gone, `/tmp/claude-clone` gone. `odoo-server`, nginx and
PostgreSQL were not touched.

## 6. Release

Deploy notes read first: the last releases were Codex's (10:17–10:53 UTC) and Fable's nginx change; nothing of
mine had been carried live by another release (SF11). The first attempt at 01:01 Sydney (14:01 UTC) was refused
by the release script before it did anything (`NOTES_BUSY`): my two early `claude_clone up` STARTs had no DONE
(SF52). Two DONE lines closed them; the second attempt ran. Line written by the script:

`2026-12-07 14:01 UTC | Opus SETTINGSFLOW P6 | START … 14:10 UTC | DONE | pb_settings,pb_guided_studio,pb_leave_setup,pb_org_structure,pb_demo_seed,pb_payroll_ai_insights | payobook,payobook_template,p0clone,rize,sudima | 515s down, 532s total | tier=normal commit=5d7225da9 backup=nightly` — **RESULT: OK** (8 December 2026, 1:01–1:10 am Sydney).

**Versions** (installed = manifest on every database that has the module): pb_settings 19.0.1.15.0 ×5 ·
pb_guided_studio 19.0.1.7.0 ×5 · pb_leave_setup 19.0.1.3.3 ×5 · pb_org_structure 19.0.1.1.0 ×5 · pb_demo_seed
19.0.1.4.0 on payobook and rize (not installed on the other three) · pb_payroll_ai_insights 19.0.3.14.8 ×5.
Every upgrade EXIT=0 errors=0; scheduled jobs restored (same counts before and after); all five warmed 200.

**Content**: the six module trees on the server hash byte-identical to `5d7225da9` (skipping `__pycache__`, `*.pyc`,
`.DS_Store`). Server log since 14:01 UTC: 0 ERROR / CRITICAL.

**Live look on payobook.com** (QA login, headless browser, password read at run time and never written; only rail
steps and tiles clicked — no field, switch, button or list cell touched):
- Your company: fields in place, rail "Company: Payobook Vietnam JSC".
- Outgoing email: amber "2 failed this week" (SF-R13 unchanged), lead "Email is off here. Add a sender below.",
  the Add a sender form; nothing pressed.
- Branding: "Product name: Payobook"; Zoho: "Sign in with Zoho: On", client secret shows "Set · Replace" (never
  read back); Demo data: "46 demo people" (the fact counts again) — neither button pressed.
- Workforce › Overtime Ceilings: "Each month: 40 h", six caps with defaults; Kinds of leave: 13 on, list in place.
- People › Job structure: 50 rows and "Show more (12 left)" (paging live), "Hiring now" shows open requests.
- Console: 0 errors.

## 7. Deviations

1. **Overtime: "Default: N h" instead of a legal cap.** `pb.ot.ceiling` has no legal-cap concept or rule; the
   shared row is the shipped Vietnam figures. The step shows the shared caps as "Default" beside each field and
   refuses only physically impossible values (more hours than a day / week / fortnight has). T6 asserts the model
   has no legal-cap field.
2. **"Hiring now" is words, not a switch.** Pausing hiring needs a reason people read, and starting it needs a
   hiring request; neither fits a list switch. The column reads open hiring requests ("2 open") or "Paused" (SF48).
3. **"Paid" is a "Pay" choice** (the model has paid / partly paid / unpaid / not decided).
4. **Saves go through each screen's own server half** (Kinds of leave, Jobs, Your company, the email wizard): they
   check the reader's rights first and then write under sudo, exactly as their own screens do — so every business
   rule (pay decided before switching on, a level of the job's own company, the company whitelist, the email
   checks) applies here too. Overtime and Branding / Zoho are written under the reader's own rights.
5. **No Undo** for a picture, a secret / password, demo people, or adding a kind of leave (see §3).
6. **The wide middle** (`pbgs--wide`, a new opt-in shell modifier) for lists and Overtime: the side cards go under the
   step, as below 1180 px. Additive (W9 byte-identical).
7. **Server copy**: database owned by postgres + empty `--db-filter`; staged custom modules ahead of the server's
   addons directory instead of copying the standard addons (see §5).
8. **Demo data on live sites**: the buttons reuse the panel's own Load / Remove, which on a non-demo database file
   an approval request instead of changing anything (SF47) — so on payobook, rize, sudima and p0clone pressing them
   asks for approval (and, with no route set up, says so). Nothing was pressed on a live site.
9. **PayAI's Settings paragraph** (`pb_payroll_ai_insights`) was updated: its old sentence said the email server and
   password "stay in its own window", which is no longer true (SF8).
10. **Learn**: no lesson or Show-me anchor pointed at a removed Open button (`data-card` stays on "More options");
    nothing changed in Learn.

## 8. For P7 — configuring `GsListEditor` for the other ~23 lists

- A list step is one line in `INPLACE` (`pb_settings/static/src/js/settings_inplace.js`):
  `"<ref>": { kind: "list", list: "<key>", more: true|false }` (both refs of a card if it also shows on the main page).
- And one adapter in `LISTS[<key>]` in the same file:
  - `load(self, offset)` → `{rows, total, canWrite}` (page size `GS_LIST_PAGE` = 50; `null` = the reader may not
    look → the step goes back to facts + Open);
  - `columns(self)` → `[{key, label, type: "text"|"number"|"select"|"switch"|"static", options?, readonly?(row),
    ask?(row, value), show?(row), min?, placeholder?, width?}]`;
  - `save(self, row, key, value)` → the fresh row (throw = the server's message shown under the cell; Undo is
    automatic: the editor saves the old value back through the same `save`);
  - optional `add(self, text)` → the new row, `addLabel()`, `addedLine()`, `remove(self, row)` + `restore(self, row)`
    (archive + Undo), `removeAsk(row)` → `{title, line, ok}`, `removeLabel()`, `empty()`, `isOff(row)`.
- Prefer the screen's existing facade (it already checks rights and business rules); add a small method there for
  what it lacks (P6 added `add_job`, `set_job_active`, `job_levels`, `hiring_now`, and `days_per_year` / `pay` on
  the Kinds of leave rows).
- Fields (not lists) use `GsField` from `@pb_guided_studio/js/parts` (`type` text / number / select / color /
  secret / image; `onCommit(value)` returning `false` puts the box back) — see `SettingsInPlace` for the pattern
  (`change(field, run, undo)` gives Saved + toast + Undo).
- Ask for the wide middle (`wideStep` in `settings_studio.js`) when a list has four or more columns.
- Add each new list's words to `pb_settings.pot` and `vi_VN.po` (T10 checks every `_t` of `settings_inplace.js`).

## 9. New gotchas

SF44–SF52 in the ledger: a `t-set` over a getter (SF44), file uploads in the headless shell (SF45), the Demo data
fact (SF46), demo buttons on non-demo databases (SF47), `no_of_recruitment` defaults to 1 (SF48), the narrow middle
inside a hub (SF49), the `.pot` check and URLs (SF50), a copy database owned by `odoo` is run by the live server
(SF51), an open START in the deploy notes blocks every release (SF52).
